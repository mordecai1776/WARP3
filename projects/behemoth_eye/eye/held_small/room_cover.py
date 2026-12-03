# WARP3/projects/behemoth_eye/eye/held_small/room_cover.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/room_cover.py
#  Used by   : eye/held_small/compact.py (_one_byte - before a byte's room is given back),
#              eye/held_small/tests/test_a_compacted_page_is_let_go_once_all_it_held_is_kept.py.
#  Uses      : eye/held_small/book.py (tag_of), eye/held_small/kept_back.py (KeptBack.keep_span); numpy; (stdlib) math.
#  Description:
#    ROOM KEPT ONCE, NOT TWICE. A book's room is the places let go on its pages. Since BUILD_LOG 2224 a tensor is kept
#    back before its place becomes room, so most room already lives, byte for byte, in the kept-back book - and the
#    page that held it was then kept again whole beside the book (pages_retired/): the same bytes on disk twice
#    (measured 2026-11-25 on the Eye's book: 3.00 GB of its 3.64 GB of room already kept back).
#    RoomCover asks, for each place of room, whether its bytes are already kept back - by their tag, as they were kept
#    (plain values of a kind and shape the kept-back index names, or the bytes of a smaller form) - and keeps back, as
#    their bytes, only the places that are not: what was let go before kept-back books existed, and the pieces of a
#    place left when part of it was taken again. Then every byte a compacted page held is held elsewhere, and the page
#    can be let go instead of kept beside the book.
#    What it knows of the kept-back index is read once and grows with what it keeps; a tensor kept back meanwhile by
#    another process is not seen, so at worst a place is kept back twice - never not at all.
#  User intention (Andrew, 2026-11-25 08:24: "We need to make space and figure out what is not dehydrated and
#    compressing right or what is holding on to useless data"; 08:32: "Get it done"). Nothing is lost (2026-11-23
#    22:03: "all should be saved so none are lost").
# ============================================================================
"""Which of a book's room is already kept back, and keeping back the rest - so no let-go byte is kept twice."""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from .book import tag_of


class KeptTags:
    """Intention: what the kept-back index holds, as tags to look a place's bytes up by - read once."""

    def __init__(self, kept_back, book) -> None:
        """Intention: the tags of everything kept back (as the book named it, and as kept-back keeps it), and for
        each size the kinds and shapes a plain tensor of that size has had."""
        with kept_back.lock:
            rows = kept_back.index.execute("SELECT tag, kept_tag, dtype, shape, form FROM kept").fetchall()
            spans = kept_back.index.execute("SELECT kept_tag FROM span").fetchall()
        self.named = {bytes(r[0]) for r in rows}
        self.kept = {bytes(r[1]) for r in rows} | {bytes(r[0]) for r in spans}
        self.shapes = defaultdict(set)
        for _tag, _kept, dtype, shape, form in rows:
            if int(form) == 0:
                self._shape(dtype, shape)
        with book.one_at_a_time:
            for dtype, shape in book.index.execute("SELECT DISTINCT dtype, shape FROM tensor WHERE form = 0"):
                self._shape(dtype, shape)

    def _shape(self, dtype: str, shape: str) -> None:
        """Intention: one kind and shape noted under the size its values take."""
        dims = tuple(int(n) for n in str(shape).split(",")) if shape else ()
        self.shapes[math.prod(dims) * np.dtype(str(dtype)).itemsize].add((str(dtype), dims))

    def holds(self, data: bytes) -> bool:
        """Intention: whether these bytes are already kept back - as bytes, or as the values of a plain tensor."""
        if tag_of(np.frombuffer(data, dtype=np.uint8)) in self.kept:
            return True
        for dtype, dims in self.shapes.get(len(data), ()):
            if tag_of(np.frombuffer(data, dtype=np.dtype(dtype)).reshape(dims)) in self.named:
                return True
        return False


class RoomCover:
    """Intention: a book's room made sure of - each place already kept back, or kept back now."""

    def __init__(self, book) -> None:
        """Intention: the book; what its kept-back book holds is read when first asked."""
        self.book = book
        self.tags = None

    def cover(self, rows) -> dict:
        """Intention: every (page, place, bytes) of room made sure of. {"held", "kept", "kept_bytes"}."""
        done = {"held": 0, "kept": 0, "kept_bytes": 0}
        kept_back = self.book.kept_back()
        if self.tags is None:
            self.tags = KeptTags(kept_back, self.book)
        for page, place, size in rows:
            data = bytes(self.book._kept_bytes(str(page), int(place), int(size)))
            if self.tags.holds(data):
                done["held"] += 1
                continue
            self.tags.kept.add(kept_back.keep_span(str(page), int(place), data))
            done["kept"] += 1
            done["kept_bytes"] += len(data)
        return done
