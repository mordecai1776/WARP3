# WARP3/projects/behemoth_eye/eye/tests/test_a_dropped_not_a_number_name_is_counted.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_dropped_not_a_number_name_is_counted.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/relations/book.py (RelationBook.saw, saw_many, kept, restore); torch.
#  Description:
#    BUILD_LOG 2946. A name that answered not-a-number is dropped from its set before anything is read. It used to
#    vanish from the record. Now the book's gap record counts it at the drop, in both saw and saw_many:
#    `dropped_nan` (names), `dropped_nan_sets` (sets that lost any), `dropped_nan_whole_sets` (sets that lost every
#    name). It stays out of the partial's kept / left-out counts and its share. The counts are kept and come back.
#  User intention (muse-3766: "not measured must be filed as not measured, never as absent").
# ============================================================================
from __future__ import annotations

import torch

from projects.behemoth_eye.eye.relations.book import RelationBook

HOT = torch.tensor([0.1, 0.9, 0.4, 0.7, 0.2, 0.8])
NAN = torch.full((6,), float("nan"))


def _known() -> RelationBook:
    """Intention: a book that has kept "hot" and "cold"."""
    book = RelationBook("cpu")
    book.saw({"hot": HOT, "cold": HOT.clone()})
    book.saw({"hot": HOT, "cold": 1.0 - HOT})
    return book


def test_saw_counts_a_dropped_name_apart_from_the_partial():
    """Intention: one NaN name in a set is counted as dropped, not as kept or left out."""
    book = _known()
    book.saw({"hot": HOT, "cold": HOT, "broken": NAN})
    assert book.gaps["dropped_nan"] == 1 and book.gaps["dropped_nan_sets"] == 1
    assert book.gaps.get("dropped_nan_whole_sets", 0) == 0
    assert book.gaps.get("partial", 0) == 0


def test_a_set_that_lost_every_name_is_filed():
    """Intention: a set where every name dropped is not silence - it is counted as a whole dropped set."""
    book = _known()
    sets_before = book.gaps["sets"]
    assert book.saw({"a": NAN, "b": NAN}) == 0.0
    assert book.gaps["dropped_nan"] == 2 and book.gaps["dropped_nan_whole_sets"] == 1
    assert book.gaps["sets"] == sets_before


def test_saw_many_counts_at_the_drop_too():
    """Intention: the same counts from saw_many, one per set, including a set that lost every name."""
    book = _known()
    book.saw_many([{"hot": HOT, "cold": HOT, "x": NAN}, {"hot": HOT, "cold": HOT, "x": NAN}, {"y": NAN}])
    assert book.gaps["dropped_nan"] == 3
    assert book.gaps["dropped_nan_sets"] == 3 and book.gaps["dropped_nan_whole_sets"] == 1


def test_the_counts_are_kept_and_come_back():
    """Intention: the dropped counts travel with the book."""
    book = _known()
    book.saw({"hot": HOT, "z": NAN})
    back = RelationBook.restore(book.kept(), "cpu")
    assert back.gaps["dropped_nan"] == 1 and back.gaps["dropped_nan_sets"] == 1
