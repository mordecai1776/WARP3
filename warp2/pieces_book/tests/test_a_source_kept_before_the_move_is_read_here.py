# WARP3/warp2/pieces_book/tests/test_a_source_kept_before_the_move_is_read_here.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/tests/test_a_source_kept_before_the_move_is_read_here.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/pieces_book/turn.py (_source).
#  Description:
#    A shelf entry kept before the move names its source under WARP2's state folder; the pieces book reads it from
#    the same place in this warp's state folder. Fails on the old file, which has no such reading: seen 2026-12-03
#    12:08 UTC, the next edition stopped on WARP2\state\store\tags\dehydrated\book-0001.json.
#  User intention (Andrew, 2026-11-21): the warp moved to WARP3, nothing thrown away. BUILD_LOG 2585.
# ============================================================================
"""A pieces-book source written under WARP2's state is read from this warp's state."""
from __future__ import annotations

from warp2.pieces_book.turn import _source


def test_a_warp2_source_is_read_from_this_state(tmp_path):
    state = tmp_path / "WARP3" / "state"
    kept = state / "store" / "tags" / "dehydrated" / "book-0001.json"
    kept.parent.mkdir(parents=True)
    kept.write_text("{}")
    root = state / "store" / "pieces_book" / "varint"
    root.mkdir(parents=True)
    old = r"C:\Users\morde\OneDrive\Desktop\APEX\WARP2\state\store\tags\dehydrated\book-0001.json"
    assert _source({"source": old}, root) == str(kept)


def test_a_source_that_is_there_is_as_it_was(tmp_path):
    there = tmp_path / "a.json"
    there.write_text("{}")
    assert _source({"source": str(there)}, tmp_path) == str(there)
