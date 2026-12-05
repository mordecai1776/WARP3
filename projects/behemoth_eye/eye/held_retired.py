# WARP3/projects/behemoth_eye/eye/held_retired.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_retired.py
#  Used by   : eye/eye.py (Eye.teach and Eye.hold put each held-back piece in through HeldRetired.hold);
#              eye/warp_eye.py (WarpEye._write_all writes the pieces that left the held set, beside parts.json);
#              eye/tests/test_a_held_piece_past_the_cap_is_kept.py.
#  Uses      : warp2/record/kept_file.py (the counts file, written whole); pickle and zlib from the standard library.
#  Description:
#    A HELD PIECE THAT LEAVES THE HELD SET IS KEPT, NOT DROPPED. Each concept measures on its newest HELD_PIECES (32)
#    held-back pieces (eye.py). Before this, the 33rd held piece pushed the oldest out of the deque and it was gone:
#    never trained on, never measured, never stored. Grok 996 and Muse 3149/3154 named it against Andrew's
#    "Everything should be kept". The protocol answers it (Andrew's word; "A compact version is fine"), so it is
#    settled here: the piece that leaves the held set is moved into the Eye's `retired_held` (in memory), and at each
#    save it is appended, compressed, to `held_retired.book` in the Eye's home, one frame per piece, with its concept
#    and its side (is / is not). The measure still reads only the newest 32 per concept, as before. A retired piece is
#    never trained on by this code (it was held because it was never trained on, and it stays so), so it can later be
#    used to measure again. `read` gives every kept piece back. A write that fails keeps the pieces in memory for the
#    next save and writes the error beside the book; it never stops the save.
#  User intention (Andrew, muse-503/510): "Why the fuck was nothing kept. Everything should be kept. Even if it
#    failed it learned." "A compact version is fine." (2026-11-01): held-back pieces, never trained on, judge training.
# ============================================================================
"""Held-back pieces that age out of a concept's held set are kept on disk, never dropped."""
from __future__ import annotations

import pickle
import time
import zlib
from collections import deque
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

BOOK = "held_retired.book"
COUNTS = "held_retired.json"
ERRORS = "held_retired.errors.txt"


class HeldRetired:
    """Intention: moves a piece leaving a concept's held set into keeping, and writes the kept ones to the Eye's home."""

    def __init__(self, home: Path) -> None:
        """Intention: the Eye's home folder, where parts.json and the book of retired held pieces live."""
        self.home = Path(home)

    @staticmethod
    def hold(eye, name: str, piece: tuple, cap: int) -> None:
        """Intention: one piece held back for `name`; if the held set is full, its oldest piece is kept, not dropped."""
        held = eye.held.setdefault(name, deque(maxlen=cap))
        if held.maxlen is not None and len(held) >= held.maxlen:
            HeldRetired.retired(eye).setdefault(name, []).append(held[0])
        held.append(piece)

    @staticmethod
    def retired(eye) -> dict:
        """Intention: the Eye's pieces that left a held set and are not yet written (an Eye saved before this has none)."""
        if not isinstance(getattr(eye, "retired_held", None), dict):
            eye.retired_held = {}
        return eye.retired_held

    def keep(self, eye) -> int:
        """Intention: appends every retired piece to the book, compressed, then lets go of it in memory; the count."""
        waiting = self.retired(eye)
        frames = [(name, piece) for name, pieces in waiting.items() for piece in pieces]
        if not frames:
            return 0
        from .keeping import _piece_kept
        counts = self.counts()
        with open(self.home / BOOK, "ab") as book:
            for name, (taken, is_it) in frames:
                body = zlib.compress(pickle.dumps({"concept": name, "is_it": bool(is_it), "piece": _piece_kept(taken)},
                                                  protocol=4))
                book.write(len(body).to_bytes(8, "little") + body)
                counts[name] = counts.get(name, 0) + 1
        write_kept(self.home / COUNTS, counts, indent=1, sort_keys=True)
        waiting.clear()
        return len(frames)

    def keep_safely(self, eye) -> int:
        """Intention: the book never stops the Eye's save; a failure is written down and the pieces wait for the next."""
        try:
            return self.keep(eye)
        except Exception as error:  # noqa: BLE001 - any failure here is reported, the save goes on, nothing is dropped
            try:
                with open(self.home / ERRORS, "a", encoding="utf-8") as log:
                    log.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {type(error).__name__}: {error}\n")
            except OSError:
                pass
            return 0

    def counts(self) -> dict:
        """Intention: how many retired pieces each concept has in the book so far (empty before the first)."""
        return dict(read_kept(self.home / COUNTS, dict))

    def read(self):
        """Intention: every kept piece back, in the order kept: (concept, (taken, is_it))."""
        from .keeping import _piece_back
        path = self.home / BOOK
        if not path.exists():
            return
        with open(path, "rb") as book:
            while True:
                size = book.read(8)
                if len(size) < 8:
                    return
                frame = pickle.loads(zlib.decompress(book.read(int.from_bytes(size, "little"))))
                yield frame["concept"], (_piece_back(frame["piece"]), bool(frame["is_it"]))
