# WARP3/warp2/store/small_kg/tests/test_the_names_part_says_what_it_unfolded.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_the_names_part_says_what_it_unfolded.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/small_kg/names.py (UnfoldTally, BookPages.nests),
#              warp2/store/small_kg/kg.py (SmallKG.attributed, last_read).
#  Description:
#    The first derive_work after the 2788 reload (2026-12-08 03:39 UTC) said
#    its research_lift read took 42.8 s, all of it turning codes into names
#    (lock 0, pages 0.03). So the names part now says what it unfolded: how
#    many different codes, page files read and stretches unfolded, and their
#    seconds. Checked: a page read is counted once (a second ask is held),
#    and an attribute read carries names_split with the answer unchanged.
#  User intention (Andrew, 2026-10-16): the builder fixes what goes wrong in
#    the warp on its own, with a test that fails on the old code.
# ============================================================================
"""The small KG's names part says what it unfolded and how long that took."""
from __future__ import annotations

import threading

import numpy as np

from warp2.store.small_kg.kg import SmallKG
from warp2.store.small_kg.names import BookPages, UnfoldTally


def test_a_page_read_is_counted_once(tmp_path):
    """Intention: reading a page's nests counts one page; asking again finds it held and counts nothing more."""
    (tmp_path / "page-0001.signatures").write_bytes(b"\x01\x00")
    book = BookPages.__new__(BookPages)
    book.paths, book.tally = [tmp_path / "page-0001.json"], UnfoldTally()
    assert book.nests(0) == b"\x01\x00"
    assert book.nests(0) == b"\x01\x00"
    said = book.tally.said()
    assert said["pages_unfolded"] == 1 and said["page_seconds"] >= 0.0
    assert said["stretches_unfolded"] == 0


class _Names:
    """Intention: stand-in names - each code's text is its number; each call unfolds one stretch."""

    def __init__(self):
        """Intention: a book with an empty tally."""
        self.book = type("Book", (), {})()
        self.book.tally = UnfoldTally()

    def of_codes(self, codes):
        """Intention: texts of codes, counting one stretch unfolded and the different codes."""
        self.book.tally.add("stretches", 0.01)
        self.last_different = len(set(np.asarray(codes).tolist()))
        return [f"t{int(c)}" for c in codes]


def test_an_attribute_read_carries_the_names_split():
    """Intention: same answer as before; last_read holds names_split with codes, stretches and pages."""
    kg = SmallKG.__new__(SmallKG)
    kg._lock = threading.RLock()
    kg.names = _Names()
    kg.catch_up = lambda: 0
    kg._edge_rows = lambda where, live: []
    kg._by_way = lambda way, text, live: (np.array([2, 1]), (np.array([7, 8]), np.array([5, 5])))
    assert kg.attributed("state") == [("t5", "t8"), ("t5", "t7")]
    split = kg.last_read["names_split"]
    assert split["different_codes"] == 3
    assert split["stretches_unfolded"] == 2 and split["pages_unfolded"] == 0
    assert abs(split["stretch_seconds"] - 0.02) < 1e-6
