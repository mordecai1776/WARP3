# WARP3/projects/behemoth_eye/eye/held_small/writer_note.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/writer_note.py
#  Used by   : eye/held_small/book.py (TensorBook.writing - who holds the write lock, and for how long),
#              eye/held_small/tests/test_the_book_says_who_holds_its_write_lock.py.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept - the note written whole), warp2/record/swallowed.py
#              (noted - a note that could not be written is counted, not hidden), warp2/control/windows.py
#              (WindowsHands.alive - is a noted holder still running, 2238); (stdlib) json, os, sys, time, pathlib.
#  Description:
#    WHO HOLDS A TENSOR BOOK'S WRITE LOCK, AND FOR HOW LONG. A book's writing() holds the index's write lock from an
#    epoch's first tensor to its last. On 2026-11-24 train_eye 20920 failed "database is locked" because a hand-run
#    upkeep turn held the kept-back book's lock - and nothing in the book said who held it or how long (Codex 599,
#    Muse 2350/2353: measure the holder and the hold before any change to the wait). So, while the lock is held,
#    writer.now.json in the book's folder says the holder (pid, what it was started as, since when); when it is let
#    go, a line goes into writer.log.jsonl with the hold's seconds and how it ended (every hold of a second or more -
#    the ones another writer could wait on). A writer that finds the lock taken names the holder in its error.
#    The note is best-effort: a note that cannot be written never stops the book from writing. Nothing about the
#    lock or its wait is changed here - this only measures.
#    BUILD_LOG 2238 (Codex 600 via Muse 2355): A NOTE CLEARS ONLY ITSELF. The note used to be cleared after COMMIT,
#    when the lock was already free - a successor could write its note first and have it wiped. Now the book clears
#    its note while it still holds the lock (clear_own, before COMMIT / ROLLBACK), and only a note that names this very
#    hold (same pid and since) is ever cleared. A note whose pid is no longer running (a writer that crashed) is said
#    as stale - holder unknown - never named as the holder.
#  User intention (Andrew, 2026-10-16: measure first, then fix; protocol "best-found-so-far", "keep everything").
# ============================================================================
"""Who holds a tensor book's write lock, since when, and how long each hold lasted."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

# Intention: a hold this long or longer is logged - long enough that another writer could be waiting on it.
LOGGED_FROM_SECONDS = 1.0


class WriterNote:
    """Intention: the holder of one book's write lock, written beside its index while held, logged when let go."""

    def __init__(self, home) -> None:
        """Intention: the book's folder; the note and the log live beside its index."""
        self.home = Path(home)
        self.now_path = self.home / "writer.now.json"
        self.log_path = self.home / "writer.log.jsonl"
        self.since = None

    def took(self) -> None:
        """Intention: say, beside the index, that this process holds the lock from now."""
        from warp2.record.kept_file import write_kept   # warp2 is loaded only when a book writes (as kept_back.py)
        from warp2.record.swallowed import noted
        self.since = time.time()
        note = {"pid": os.getpid(), "since": round(self.since, 3), "started_as": " ".join(sys.argv[:3])}
        try:
            write_kept(self.now_path, note)
        except OSError as exc:
            noted("held_small.writer_note.took", exc)

    def let_go(self, outcome: str) -> float | None:
        """Intention: the hold's seconds; a hold of a second or more is logged with how it ended; the note cleared."""
        if self.since is None:
            return None
        from warp2.record.kept_file import write_kept
        from warp2.record.swallowed import noted
        held = time.time() - self.since
        line = {"pid": os.getpid(), "since": round(self.since, 3), "held_seconds": round(held, 3), "outcome": outcome}
        self.clear_own()   # already cleared while the lock was held, when the book did so; harmless again
        self.since = None
        try:
            if held >= LOGGED_FROM_SECONDS:
                with self.log_path.open("a", encoding="utf-8") as log:
                    log.write(json.dumps(line) + "\n")
        except OSError as exc:
            noted("held_small.writer_note.let_go", exc)
        return held

    def clear_own(self) -> bool:
        """Intention (2238): clear the note only when it names this very hold (this pid, this since) - never a
        successor's note; called by the book while it still holds the lock. True when it cleared."""
        if self.since is None:
            return False
        from warp2.record.kept_file import UnreadableKept, read_kept, write_kept
        from warp2.record.swallowed import noted
        try:
            note = read_kept(self.now_path, {})
        except UnreadableKept as exc:
            noted("held_small.writer_note.clear_own", exc)
            return False
        if not isinstance(note, dict) or note.get("pid") != os.getpid() or note.get("since") != round(self.since, 3):
            return False
        try:
            write_kept(self.now_path, {})
        except OSError as exc:
            noted("held_small.writer_note.clear_own", exc)
            return False
        return True

    def holder(self) -> dict:
        """Intention: who holds the lock now, as its note says (empty when no one has said), with seconds held so far;
        a note that cannot be read is said as unreadable, with why."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            note = read_kept(self.now_path, {})
        except UnreadableKept as exc:
            return {"unreadable": str(exc)}
        if not isinstance(note, dict) or "since" not in note:
            return {}
        note["held_so_far_seconds"] = round(time.time() - float(note["since"]), 3)
        return note

    def named(self, error: Exception) -> str:
        """Intention: a lock error's words with the holder named, or said unknown - never a guess."""
        who = self.holder()
        if not who:
            return f"{error} (holder: not noted)"
        if "unreadable" in who:
            return f"{error} (holder note unreadable: {who['unreadable']})"
        if running(who.get("pid")) is False:
            return (f"{error} (holder unknown: the note names pid {who.get('pid')}, which is no longer running - "
                    f"a stale note)")
        return (f"{error} (held by pid {who.get('pid')}, started as {who.get('started_as')!r}, "
                f"for {who['held_so_far_seconds']} s so far)")


def running(pid) -> bool | None:
    """Intention (2238): whether a noted pid is still running - True, False, or None when it cannot be told
    (an unsure answer is never taken as gone)."""
    if not isinstance(pid, int) or isinstance(pid, bool):
        return None   # a note without a whole-number pid cannot be told about
    if pid == os.getpid():
        return True
    try:
        if os.name == "nt":
            from warp2.control.windows import WindowsHands
            return WindowsHands().alive(pid)
        os.kill(pid, 0)   # POSIX: signal 0 only asks
        return True
    except ProcessLookupError:  # fault: ok - "no such process" is the answer asked for: the noted holder is gone
        return False
    except OSError:  # fault: ok - an unsure answer (no right to ask, Windows unsure) is said unknown, never gone
        return None
