# WARP3/projects/behemoth_eye/eye/tests/test_a_gap_never_measured_is_not_zero.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_gap_never_measured_is_not_zero.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/relations/book.py (RelationBook); torch.
#  Description:
#    The relation book's mean gap is over the sets whose gap was measured (BUILD_LOG 2940). A set with nothing kept
#    to compare it with - its names never met before - is counted apart as not measured, and never pulls the mean
#    toward 0. Checked: the first set (nothing kept) is not measured; measured_gap says None, gap_of keeps its plain
#    0.0; the mean after a measured set is that set's gap alone; saw_many counts the same way; a book kept before the
#    split files its old sets as measured_unknown (2941); saw_many and Eye._gap_of leave unmeasured sets out (2941).
#  User intention (muse-3748/3749, on the protocol's "temperatures, not bars"): "never met is not zero" and
#    "part met is not whole".
# ============================================================================
from __future__ import annotations

import torch

from projects.behemoth_eye.eye.relations.book import RelationBook


def _set(flip: bool = False) -> dict:
    """Intention: one set of looks for two names - together, or one the other's opposite."""
    hot = torch.tensor([0.1, 0.9, 0.4, 0.7, 0.2, 0.8])
    return {"hot": hot, "cold": (1.0 - hot) if flip else hot.clone()}


def test_a_set_with_nothing_kept_is_not_measured_and_moves_no_mean():
    """Intention: the first set has nothing to be compared with - not measured, and the mean is not touched."""
    book = RelationBook("cpu")
    names, rows = ["hot", "cold"], torch.stack(list(_set().values()))
    assert book.measured_gap(names, rows) is None
    assert book.gap_of(names, rows) == 0.0
    book.saw(_set())
    assert book.gaps["not_measured"] == 1 and book.gaps["measured"] == 0
    assert book.gaps["sets"] == 1


def test_the_mean_is_over_measured_sets_only():
    """Intention: after one unmeasured set and one measured one, the mean is the measured gap - not half of it."""
    book = RelationBook("cpu")
    book.saw(_set())
    gap = book.saw(_set(flip=True))
    assert gap > 0.0
    assert book.gaps["measured"] == 1 and book.gaps["not_measured"] == 1
    assert abs(book.gaps["mean"] - gap) < 1e-6


def test_saw_many_counts_the_same_way():
    """Intention: the batched path keeps unmeasured sets apart too."""
    book = RelationBook("cpu")
    book.saw_many([_set(), _set()])
    assert book.gaps["sets"] == 2 and book.gaps["not_measured"] == 2 and book.gaps["mean"] == 0.0


def test_a_book_kept_before_the_split_files_its_old_sets_as_measured_unknown():
    """Intention (BUILD_LOG 2941; muse-3760): an old save's mean was over every set, measured or not - its sets keep
    their weight in the mean but are filed as measured_unknown, not relabelled as measured."""
    book = RelationBook("cpu")
    book.saw(_set())
    kept = book.kept()
    kept["gaps"] = {"sets": 5, "mean": 0.25}
    back = RelationBook.restore(kept, "cpu")
    assert back.gaps["measured_unknown"] == 5 and back.gaps["measured"] == 0 and back.gaps["not_measured"] == 0
    assert back.gaps["mean"] == 0.25

    back._count_gap(0.85)
    assert abs(back.gaps["mean"] - (0.25 * 5 + 0.85) / 6) < 1e-9 and back.gaps["measured"] == 1


def test_saw_many_says_none_for_a_run_it_could_not_measure():
    """Intention (BUILD_LOG 2941): the batched path hands back None, not 0.0, for an unmeasured run."""
    book = RelationBook("cpu")
    said = book.saw_many([_set()])
    assert said[0][0] is None and said[0][1] > 0


def test_the_looks_gap_leaves_unmeasured_sets_out():
    """Intention (BUILD_LOG 2941; muse-3760 "same hole one level up"): Eye._gap_of over one measured set and one
    unmeasured set is the measured set's gap alone, not pulled toward 0."""
    from types import SimpleNamespace
    from projects.behemoth_eye.eye.eye import Eye
    book = RelationBook("cpu")
    book.saw(_set())
    book.saw(_set())
    flip = _set(flip=True)
    alone = book.measured_gap(list(flip), torch.stack(list(flip.values())))
    assert alone is not None and alone > 0.0
    never = {"warm": torch.tensor([0.1, 0.5, 0.9]), "cool": torch.tensor([0.9, 0.5, 0.1])}
    fake = SimpleNamespace(concept_relations=book, _related_run=None)
    run = SimpleNamespace(strengths=[flip, never])
    assert abs(Eye._gap_of(fake, run) - alone) < 1e-6
