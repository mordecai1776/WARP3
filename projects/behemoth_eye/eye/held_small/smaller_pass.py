# WARP3/projects/behemoth_eye/eye/held_small/smaller_pass.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/smaller_pass.py
#  Used by   : run by hand or by the warp's command lane:
#              python -m behemoth_eye.eye.held_small.smaller_pass <book folder> pictures|weights [keep_back];
#              eye/held_small/tests/test_a_whole_book_is_made_smaller_in_one_pass.py.
#  Uses      : eye/held_small/rewrite.py (rewrite_byte), eye/held_small/upkeep.py (_unnamed_pages),
#              eye/held_small/forms.py (Picture, PNG_MARK, Lanes, trying_room), eye/held_small/epochs.py (room_now),
#              eye/held_small/book.py (TensorBook); numpy; (stdlib) multiprocessing, os, sys, time, pathlib.
#  Description:
#    A WHOLE BOOK MADE SMALLER IN ONE PASS. The upkeep turn tries a few tensors a turn; a book that grew far faster
#    than that (the pictures' book: 45,041 pictures, 40.4 GB, kept whole) is gone over here once:
#      * the tensors a maker wants (a picture's PNG bytes; a 16-bit weight) are found, byte by byte of their tags;
#      * for each byte, the smaller forms are made side by side in processes of their own, OUTSIDE the book's lock,
#        each read back and checked byte for byte where it is made;
#      * the byte's pages are then written again once, with those forms in place (rewrite.py), and the pages left
#        behind let go once all they held is held elsewhere (upkeep._unnamed_pages, BUILD_LOG 2244).
#    The bytes holding most of what the maker wants go first, so the most room comes back soonest. A tensor whose
#    trying would take more memory than the machine has free now waits for a later pass, and is said. A pass stopped
#    part way has lost nothing: every byte written is whole, and the next pass takes what is left.
#    How many processes: half of what the machine has, so the warp keeps running beside it.
#  User intention (Andrew, 2026-11-25 08:24: "We need to make space ..."; 17:57: "Yes" - the pictures and the house
#    models next).
# ============================================================================
"""Every tensor of a book a maker can keep smaller, made smaller in one pass, byte by byte of the book's pages."""
from __future__ import annotations

import multiprocessing
import os
import sys
import time
from pathlib import Path

import numpy as np


class PictureMaker:
    """Intention: a picture the pictures' book keeps as its PNG bytes, kept as form 6 (what the PNG is made of)."""

    name = "pictures"

    def __init__(self) -> None:
        """Intention: the form, learning as it goes in the process it runs in."""
        from .forms import Picture
        self.form = Picture()
        self.number = Picture.number

    @staticmethod
    def wants(row: tuple, head: bytes) -> bool:
        """Intention: a byte tensor kept whole that is a PNG file."""
        from .forms import PNG_MARK
        _tag, _page, _place, _size, dtype, shape, form = row
        return int(form) == 0 and str(dtype) == "|u1" and "," not in str(shape) and head.startswith(PNG_MARK)

    def make(self, raw: bytes, dtype: str, shape: tuple):
        """Intention: the kept form, read back the same - or None when it is not smaller or does not read back."""
        kept = self.form._made(raw)
        if kept is None or len(kept) >= len(raw):
            return None
        back = np.asarray(self.form.unpack(kept, dtype, shape, []))
        return kept if back.tobytes() == raw else None


class WeightsMaker:
    """Intention (BUILD_LOG 2252): a weight of two or more bytes a value kept whole, kept as its byte lanes - each the
    least of as it is, by its set group, or against Zipf's law adjusted to the lane's own median place (form 5)."""

    name = "weights"

    def __init__(self) -> None:
        """Intention: the lane form."""
        from .forms import Lanes
        self.form = Lanes()
        self.number = Lanes.number

    @staticmethod
    def wants(row: tuple, head: bytes) -> bool:
        """Intention: a tensor kept whole whose values take two bytes or more."""
        _tag, _page, _place, _size, dtype, _shape, form = row
        return int(form) == 0 and np.dtype(str(dtype)).itemsize >= 2

    def make(self, raw: bytes, dtype: str, shape: tuple):
        """Intention: the lanes, read back the same - or None when not smaller."""
        values = np.frombuffer(raw, dtype=np.dtype(dtype)).reshape(shape)
        kept = self.form.pack(values, [])
        if len(kept) >= len(raw):
            return None
        back = np.asarray(self.form.unpack(kept, dtype, shape, []))
        return kept if back.tobytes() == raw else None


MAKERS = {"pictures": PictureMaker, "weights": WeightsMaker}
_maker = {}


def _make_one(job: tuple):
    """Intention: in a helper process - one tensor's smaller form made from its bytes on its page; (tag, its place,
    the kept bytes or None)."""
    kind, home, tag, page, place, size, dtype, shape = job
    if kind not in _maker:
        _maker[kind] = MAKERS[kind]()
    with open(Path(home) / page, "rb") as f:
        f.seek(place)
        raw = f.read(size)
    try:
        kept = _maker[kind].make(raw, dtype, shape)
    except Exception as trouble:  # fault: ok - a tensor this form cannot make is kept as it is; said in the count
        return tag, (page, place, size), None, f"{type(trouble).__name__}: {trouble}"
    return tag, (page, place, size), kept, ""


class SmallerPass:
    """Intention: one pass over a book for one maker."""

    def __init__(self, book, kind: str, say=print) -> None:
        """Intention: the book, which maker, where lines are said."""
        self.book, self.kind, self.say = book, kind, say
        self.maker = MAKERS[kind]()

    def wanted(self) -> dict:
        """Intention: {byte: [(tag, page, place, bytes, dtype, shape)]} - what the maker wants, by the byte of the
        page it is on."""
        from .compact import PAGE
        with self.book.one_at_a_time:
            rows = self.book.index.execute(
                "SELECT tag, page, place, bytes, dtype, shape, form FROM tensor WHERE form = 0").fetchall()
        by_byte, handles = {}, {}
        try:
            for row in rows:
                page, place = row[1], int(row[2])
                f = handles.get(page) or handles.setdefault(page, open(self.book.home / page, "rb"))
                f.seek(place)
                if self.maker.wants(row, f.read(16)):
                    m = PAGE.match(page)
                    by_byte.setdefault(m.group(1), []).append((bytes(row[0]), page, place, int(row[3]), str(row[4]),
                                                              tuple(int(n) for n in str(row[5]).split(",") if n)))
        finally:
            for f in handles.values():
                f.close()
        return by_byte

    def run(self) -> dict:
        """Intention: every byte, most wanted bytes first; what came of it."""
        from .epochs import room_now
        from .forms import trying_room
        from .rewrite import rewrite_byte
        from .upkeep import _unnamed_pages
        began = time.monotonic()
        by_byte = self.wanted()
        total = sum(r[3] for rows in by_byte.values() for r in rows)
        self.say(f"{self.kind}: {sum(len(v) for v in by_byte.values()):,} tensors, {total / 1e9:.2f} GB, "
                 f"on {len(by_byte)} bytes' pages")
        done = {"tensors": 0, "smaller": 0, "bytes_before": 0, "bytes_after": 0, "waiting": 0, "failed": 0,
                "pages_let_go": 0}
        workers = max(1, (os.cpu_count() or 2) // 2)
        seen = 0
        with multiprocessing.get_context("spawn").Pool(workers) as pool:
            for byte, rows in sorted(by_byte.items(), key=lambda kv: -sum(r[3] for r in kv[1])):
                fits = [r for r in rows if trying_room(r[3], np.dtype(r[4]).itemsize) <= room_now()]
                done["waiting"] += len(rows) - len(fits)
                jobs = [(self.kind, str(self.book.home), *r) for r in fits]
                made = {}
                for tag, at, kept, trouble in pool.imap_unordered(_make_one, jobs):
                    if kept is not None:
                        made[tag] = (self.maker.number, at, kept)
                    done["failed"] += bool(trouble)
                got = rewrite_byte(self.book, byte, made, self.say)
                _kept, gone = _unnamed_pages(self.book, self.say)
                done["pages_let_go"] += len(gone)
                done["tensors"] += len(rows)
                done["smaller"] += got["smaller"]
                done["bytes_before"] += got["bytes_before"]
                done["bytes_after"] += got["bytes_after"]
                seen += sum(r[3] for r in rows)
                rate = seen / max(1e-9, time.monotonic() - began)
                self.say(f"  {seen / 1e9:.2f} of {total / 1e9:.2f} GB gone over ({seen / max(total, 1):.0%}); "
                         f"the byte's pages {got['bytes_before'] / 1e6:,.0f} -> {got['bytes_after'] / 1e6:,.0f} MB; "
                         f"about {(total - seen) / max(rate, 1) / 60:.0f} min left")
        done["seconds"] = round(time.monotonic() - began, 1)
        return done


def main(args: list) -> None:
    """Intention: `<book folder> <maker> [keep_back]` - the pass, each line said as it happens.

    `keep_back` says whether the book this pass opens keeps back what it lets go, and it must be "no" FOR A BOOK
    THAT IS ITSELF A KEPT-BACK BOOK (BUILD_LOG 2495). The kept-back book is opened with keeping-back off
    everywhere else (kept_back.py), because a book that keeps back its own kept-back tensors would write the pile
    a second time instead of making it smaller - and that pile is 69.8 GB. Left out, it is on, as it always was.
    """
    from .book import TensorBook
    say = lambda line: print(time.strftime("%H:%M:%S"), line, flush=True)  # noqa: E731
    keep_back = not (len(args) > 2 and str(args[2]).lower() in ("no", "0", "off", "false"))
    say(f"the book at {args[0]} for {args[1]}, keeping back what it lets go: {'yes' if keep_back else 'no'}")
    book = TensorBook(Path(args[0]), keep_back=keep_back)
    try:
        say(f"done: {SmallerPass(book, args[1], say).run()}")
    finally:
        book.close()


if __name__ == "__main__":
    main(sys.argv[1:])
