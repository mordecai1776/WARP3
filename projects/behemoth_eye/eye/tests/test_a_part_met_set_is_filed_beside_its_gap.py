# WARP3/projects/behemoth_eye/eye/tests/test_a_part_met_set_is_filed_beside_its_gap.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_part_met_set_is_filed_beside_its_gap.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/relations/book.py (RelationBook.part_met, saw, saw_many); torch.
#  Description:
#    A set where some names are kept and some were never kept is "part met": its gap is read over the kept names
#    only, so beside it the book files the kept count, the left-out count and the left-out names' share of the
#    looks tried in THIS set (BUILD_LOG 2944). Checked: a whole-met or never-met set is not part-met; the share is
#    counted in this set only; a set where no look answered has its share "not measured", never 0; saw and
#    saw_many file the partial record and keep the partial gap in the mean (no cut-off).
#  User intention (muse-3749 "part met is not whole"; muse-3763 "this set only", "not measured, never 0").
# ============================================================================
from __future__ import annotations

import torch

from projects.behemoth_eye.eye.relations.book import RelationBook

HOT = torch.tensor([0.1, 0.9, 0.4, 0.7, 0.2, 0.8])


def _known() -> RelationBook:
    """Intention: a book that has kept "hot" and "cold" (two sets, so the second is measured)."""
    book = RelationBook("cpu")
    book.saw({"hot": HOT, "cold": HOT.clone()})
    book.saw({"hot": HOT, "cold": 1.0 - HOT})
    return book


def test_whole_met_and_never_met_sets_are_not_part_met():
    """Intention: all names kept, or none kept, is not a partial."""
    book = _known()
    assert book.part_met(["hot", "cold"], torch.stack([HOT, HOT])) is None
    assert book.part_met(["new1", "new2"], torch.stack([HOT, HOT])) is None


def test_the_left_out_share_is_of_the_looks_in_this_set():
    """Intention (muse-3763): left-out looks / all looks tried in this set - a look a name answered on (not 0)."""
    book = _known()
    new = torch.tensor([0.0, 0.0, 0.5, 0.0, 0.0, 0.3])
    part = book.part_met(["hot", "cold", "new"], torch.stack([HOT, HOT, new]))
    assert part["kept"] == 2 and part["left_out"] == 1
    assert part["left_out_looks"] == 2 and part["looks"] == 14
    assert abs(part["left_out_look_share"] - 2 / 14) < 1e-9


def test_a_share_with_no_looks_answered_is_not_measured_never_zero():
    """Intention (muse-3763): if the looks cannot be counted, the share is None, not 0."""
    book = _known()
    zero = torch.zeros(6)
    part = book.part_met(["hot", "new"], torch.stack([zero, zero]))
    assert part["left_out"] == 1 and part["left_out_look_share"] is None


def test_saw_files_the_partial_beside_its_gap_and_keeps_it_in_the_mean():
    """Intention: a part-met set is filed under `partial`; its gap still stands in the mean (no cut-off)."""
    book = _known()
    measured_before = book.gaps["measured"]
    gap = book.saw({"hot": HOT, "cold": 1.0 - HOT, "new": torch.tensor([0.0, 0.0, 0.5, 0.0, 0.0, 0.3])})
    g = book.gaps
    assert g["partial"] == 1 and g["partial_kept"] == 2 and g["partial_left_out"] == 1
    assert g["partial_left_out_looks"] == 2 and g["partial_looks"] == 14
    assert g["partial_measured"] == 1 and abs(g["partial_mean"] - gap) < 1e-9
    assert g["measured"] == measured_before + 1


def test_saw_many_files_each_part_met_set():
    """Intention: the batched path files the same record, one for each set in the run."""
    book = _known()
    one = {"hot": HOT, "new": torch.tensor([0.0, 0.2, 0.0, 0.0, 0.0, 0.0])}
    book.saw_many([one, dict(one)])
    g = book.gaps
    assert g["partial"] == 2 and g["partial_kept"] == 2 and g["partial_left_out"] == 2
    assert g["partial_left_out_looks"] == 2 and g["partial_looks"] == 14
