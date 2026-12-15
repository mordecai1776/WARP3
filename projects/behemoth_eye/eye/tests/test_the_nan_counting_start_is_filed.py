# WARP3/projects/behemoth_eye/eye/tests/test_the_nan_counting_start_is_filed.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_nan_counting_start_is_filed.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/relations/book.py (RelationBook.saw, kept, restore), eye/hierarchy/summary.py (side); torch.
#  Description:
#    BUILD_LOG 2948. Build 2946 began counting names dropped for answering not-a-number. A book kept before that
#    had no count, and a missing key could be read as 0. Now the gap record files the set its counting began at:
#    0 for a new book, the gap set count at restore for a book kept without it. The start survives later saves,
#    and the whole gap record is written on the face of hierarchy.json (summary.side), the Eye's first receipt.
#  User intention (muse-3769: "never let a reader turn 'not counted' into 0 by not knowing the history").
# ============================================================================
from __future__ import annotations

import types

import torch

from projects.behemoth_eye.eye.hierarchy.summary import side
from projects.behemoth_eye.eye.relations.book import RelationBook

HOT = torch.tensor([0.1, 0.9, 0.4, 0.7, 0.2, 0.8])


def _known() -> RelationBook:
    """Intention: a book that has taken in a few sets."""
    book = RelationBook("cpu")
    for _ in range(3):
        book.saw({"hot": HOT, "cold": 1.0 - HOT})
    return book


def _old_shaped(book: RelationBook) -> dict:
    """Intention: the book as one kept before build 2946 - no counting start, no dropped counts."""
    kept = book.kept()
    for key in ("dropped_nan_counted_from_set", "dropped_nan", "dropped_nan_sets", "dropped_nan_whole_sets"):
        kept["gaps"].pop(key, None)
    return kept


def test_a_new_book_counts_from_set_zero():
    """Intention: a fresh book says its drops are counted from its first set."""
    assert RelationBook("cpu").gaps["dropped_nan_counted_from_set"] == 0


def test_an_old_book_files_where_counting_began():
    """Intention: a book kept before the counting gets the set count at restore, not a silent start of 0."""
    book = _known()
    sets = book.gaps["sets"]
    assert sets > 0
    back = RelationBook.restore(_old_shaped(book), "cpu")
    assert back.gaps["dropped_nan_counted_from_set"] == sets
    assert "dropped_nan" not in back.gaps


def test_the_start_survives_another_save_with_no_drops():
    """Intention: restore, drop nothing, save and restore again - the start stays where it began."""
    book = _known()
    sets = book.gaps["sets"]
    once = RelationBook.restore(_old_shaped(book), "cpu")
    once.saw({"hot": HOT, "cold": HOT.clone()})
    twice = RelationBook.restore(once.kept(), "cpu")
    assert twice.gaps["dropped_nan_counted_from_set"] == sets
    assert twice.gaps["sets"] > sets


def test_the_gap_record_is_on_the_receipt():
    """Intention: hierarchy.json's side carries the whole gap record, counting start included."""
    book = RelationBook.restore(_old_shaped(_known()), "cpu")
    hierarchy = types.SimpleNamespace(tree=None, rebuild=types.SimpleNamespace(builds=0, moved=0))
    out = side(book, hierarchy, work=False)
    assert out["gaps"]["dropped_nan_counted_from_set"] == book.gaps["sets"]
    assert out["gap"] == book.gaps["mean"]
