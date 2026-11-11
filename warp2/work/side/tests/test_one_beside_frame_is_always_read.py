# WARP2/warp2/work/side/tests/test_one_beside_frame_is_always_read.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_one_beside_frame_is_always_read.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (NoughtOrder, TrueNought,
#              ReadBudget); numpy.
#  Description:
#    A preview's true-nought reading always reads two never-taught frames:
#    the held-apart frame and the FIRST never-taught beside frame, whatever
#    the reading's time. The taught frames still come before the beside
#    frames (BUILD_LOG 1138); the other beside frames stay under the time and
#    are filed unread by name when cut. The guaranteed beside frame is named
#    on the reading; with no beside frame the reading says plainly that the
#    comparison is held-apart only.
#  User intention: Andrew: "temperatures not bars"; keep everything.
#    Muse-1122 (its view): "Guarantee one beside frame as well". BUILD_LOG 1140.
# ============================================================================
from __future__ import annotations

import time

import numpy as np

from warp2.work.side.true_image_lessons import NoughtOrder, ReadBudget, TrueNought


class Concept:
    """Intention: a concept whose correction moves every truth by 0.1, taking 0.2 s so time is really spent."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1, after 0.2 s."""
        time.sleep(0.2)
        return truth + 0.1


def _truth(high, wide):
    """Intention: a flat truth of the given size."""
    return np.zeros((3, high, wide))


def _read(budget, held, taught, beside):
    """Intention: one true-nought reading the way the preview does it; returns the filed reading."""
    rows, start = [], len(budget.skipped)
    always = NoughtOrder.always_read(held, taught, beside)
    for index, (name, truth, was_taught, off) in enumerate(NoughtOrder.ordered(held, taught, beside)):
        TrueNought().budgeted(budget, rows, Concept(), name, truth, was_taught, off, first=index in always)
    out = TrueNought.unread(TrueNought().summed(rows, "1/1"), budget.skipped[start:], [t[0] for t in taught])
    return TrueNought.beside_kept(out, NoughtOrder.guaranteed_beside(beside))


def test_the_first_beside_frame_is_read_when_time_ran_out_on_the_taught_side():
    """Intention: time for only one frame after the held-apart one goes to the taught frame, and the first beside
    frame is read anyway; the second beside frame is the named hole."""
    budget = ReadBudget(0.7)
    budget.took(4, 0.2, times=1)  # 0.05 s per pixel; each 2x2 frame costs 0.2 s
    out = _read(budget, [("held", _truth(2, 2), False, 0.2)], [("taught", _truth(2, 2), True, 0.3)],
                [("b1", _truth(2, 2), False, 0.1), ("b2", _truth(2, 2), False, 0.1)])
    read = [r["frame"] for r in out["frames"]]
    assert read == ["held", "taught", "b1"], read
    assert [s["frame"] for s in out["left_unread"]] == ["b2"]
    assert out["beside_guaranteed"] == "b1" and "comparison" not in out


def test_the_places_always_read_are_the_held_apart_and_the_first_beside():
    """Intention: places 0, the first taught frame's place (BUILD_LOG 1153) and the first beside frame's place; none
    for beside when there is no beside frame."""
    held, taught = [("h", None, False, 0)], [("t1", None, True, 0), ("t2", None, True, 0)]
    # BUILD_LOG 1153: the first taught frame (place 1) is always read too.
    assert NoughtOrder.always_read(held, taught, [("b1", None, False, 0), ("b2", None, False, 0)]) == {0, 1, 3}
    assert NoughtOrder.always_read(held, [], [("b1", None, False, 0)]) == {0, 1}
    assert NoughtOrder.always_read(held, taught, []) == {0, 1}


def test_no_beside_frame_is_filed_as_held_apart_only():
    """Intention: with no beside frame the comparison is said plainly to be held-apart only, not hidden."""
    out = _read(ReadBudget(), [("held", _truth(2, 2), False, 0.2)], [("taught", _truth(2, 2), True, 0.3)], [])
    assert out["beside_guaranteed"] is None and out["comparison"] == "held-apart only"
    assert "held-apart only" in out["said"]
