# WARP3/warp2/store/small_kg/tests/test_ended_since_fold_is_not_rebuilt_each_step.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_ended_since_fold_is_not_rebuilt_each_step.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/small_kg/kg.py (SmallKG._live, _ended_since_fold); numpy.
#  Description:
#    Which folded facts still stand is asked at every step of a walk. The
#    facts the edge ended after the fold were turned into a new array and
#    sorted (np.isin -> np.unique) on every one of those asks; on 2026-11-22
#    build_context ran 84 minutes and died of MemoryError inside it. Now the
#    marks are kept and only the facts ended since the last ask are added.
#    Checked: the answer is right, it never calls np.isin, and a fact ended
#    later is seen at the next ask.
#  User intention (Andrew, 2026-10-16): the builder fixes what goes wrong in
#    the warp on its own, with a test that fails on the old code.
# ============================================================================
"""The facts ended since the fold are marked once, not rebuilt and sorted at every step of a walk."""
from __future__ import annotations

import threading

import numpy as np

from warp2.store.small_kg import kg as kg_module
from warp2.store.small_kg.kg import SmallKG


class _Edge:
    """Intention: just the part of the edge _live reads - the facts ended after the fold, and its lock."""

    def __init__(self) -> None:
        """Intention: an edge with nothing ended yet."""
        self.ended_folded = {}
        self._lock = threading.RLock()


def _kg(folded: int) -> SmallKG:
    """Intention: a SmallKG with `folded` folded facts, none ended at the fold, without opening any build."""
    kg = SmallKG.__new__(SmallKG)
    kg._lock = threading.RLock()
    kg.ended = np.zeros(folded + 1, dtype=bool)
    kg.edge = _Edge()
    return kg


def test_live_is_right_and_never_rebuilds_the_set(monkeypatch):
    """Intention: the right facts stand, with np.isin (the old rebuild-and-sort) never called."""
    def no_isin(*_a, **_k):
        raise AssertionError("np.isin rebuilt the ended set again")

    monkeypatch.setattr(kg_module.np, "isin", no_isin)
    kg = _kg(10)
    kg.ended[2] = True
    kg.edge.ended_folded[5] = ("t", "why")
    kg.edge.ended_folded[7] = ("t", "why")
    facts = np.array([1, 2, 5, 7, 9])
    assert kg._live(facts).tolist() == [True, False, False, False, True]


def test_a_fact_ended_later_is_seen_next_time():
    """Intention: the kept marks grow with the edge - a fact ended after the first ask is not standing at the next."""
    kg = _kg(10)
    kg.edge.ended_folded[3] = ("t", "why")
    assert kg._live(np.array([3, 4])).tolist() == [False, True]
    kg.edge.ended_folded[4] = ("t", "why")
    assert kg._live(np.array([3, 4])).tolist() == [False, False]


def test_a_new_edge_starts_the_marks_again():
    """Intention: after the build is opened again (a new edge), marks from the old edge are not carried over."""
    kg = _kg(10)
    kg.edge.ended_folded[6] = ("t", "why")
    assert kg._live(np.array([6])).tolist() == [False]
    kg.edge = _Edge()
    assert kg._live(np.array([6])).tolist() == [True]
