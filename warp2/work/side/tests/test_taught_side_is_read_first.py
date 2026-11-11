# WARP2/warp2/work/side/tests/test_taught_side_is_read_first.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_taught_side_is_read_first.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (NoughtOrder, TrueNought,
#              ReadBudget); numpy.
#  Description:
#    A preview's true-nought frames are read in this order: the held-apart
#    frame, then the frames taught bent this turn, then the never-taught
#    beside frames. Under the turn's reading time the taught side is read
#    before the never-taught side, so when time runs out it is the
#    never-taught comparison that is left unread (filed by name), not the
#    claim being tested. Seq 14353 showed the old order dropping two of three
#    taught frames while all four never-taught frames were read.
#  User intention: Andrew: "temperatures not bars"; keep everything.
#    Muse-1120 (its view): "the taught side is the claim being tested, so it
#    gets read first". BUILD_LOG 1138.
# ============================================================================
from __future__ import annotations

import time

import numpy as np

from warp2.work.side.true_image_lessons import NoughtOrder, ReadBudget, TrueNought


class Concept:
    """Intention: a concept whose correction moves every truth by a fixed amount, taking a fixed time (0.2 s) so the
    reading's time is really spent frame by frame."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1, after 0.2 s."""
        time.sleep(0.2)
        return truth + 0.1


def _truth(high, wide):
    """Intention: a flat truth of the given size."""
    return np.zeros((3, high, wide))


def test_the_order_is_held_apart_then_taught_then_beside():
    """Intention: the held-apart frame first, the taught frames next, the never-taught beside frames last."""
    held = [("held", None, False, 0.2)]
    taught = [("t1", None, True, 0.3), ("t2", None, True, 0.4)]
    beside = [("b1", None, False, 0.1), ("b2", None, False, None)]
    assert [e[0] for e in NoughtOrder.ordered(held, taught, beside)] == ["held", "t1", "t2", "b1", "b2"]


def test_under_tight_time_the_never_taught_side_is_left_unread_not_the_taught():
    """Intention: with time for only one more frame after the held-apart one, the taught frame is read and the
    never-taught beside frame is the named hole."""
    budget = ReadBudget(0.7)
    budget.took(4, 0.2, times=1)  # 0.05 s per pixel measured; 0.2 s of 0.7 spent; each 2x2 frame costs 0.2 s
    rows, start = [], len(budget.skipped)
    entries = NoughtOrder.ordered([("held", _truth(2, 2), False, 0.2)], [("taught", _truth(2, 2), True, 0.3)],
                                  [("beside", _truth(2, 2), False, 0.1)])
    for index, (name, truth, taught, off) in enumerate(entries):
        TrueNought().budgeted(budget, rows, Concept(), name, truth, taught, off, first=index == 0)
    out = TrueNought.unread(TrueNought().summed(rows, "1/1"), budget.skipped[start:], ["taught"])
    assert [r["frame"] for r in out["frames"]][:2] == ["held", "taught"], "the taught frame is read before beside"
    assert out["avg_moved_taught_bent"] == 0.1 and out["taught_side_not_read"] is False
    assert [s["frame"] for s in out["left_unread"]] == ["beside"], "the never-taught frame is the one left unread"


def test_no_turn_time_still_reads_every_frame():
    """Intention: no set time reads every frame in the new order, as before."""
    budget = ReadBudget()
    rows = []
    entries = NoughtOrder.ordered([("held", _truth(2, 2), False, 0.2)], [("taught", _truth(9, 9), True, 0.3)],
                                  [("beside", _truth(9, 9), False, 0.1)])
    for index, (name, truth, taught, off) in enumerate(entries):
        TrueNought().budgeted(budget, rows, Concept(), name, truth, taught, off, first=index == 0)
    assert [r["frame"] for r in rows] == ["held", "taught", "beside"]
