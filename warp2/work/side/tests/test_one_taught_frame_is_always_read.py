# WARP2/warp2/work/side/tests/test_one_taught_frame_is_always_read.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_one_taught_frame_is_always_read.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (NoughtOrder, TrueNought,
#              ReadBudget, GuaranteedOverrun); numpy.
#  Description:
#    A preview that has taught frames always reads the FIRST of them, even
#    when the reading's time is already used up, the way the held-apart frame
#    and the first beside frame are always read. So the taught side is never
#    wholly cut: taught_side_not_read stays false whenever a taught frame
#    exists. The other taught frames stay under the time and are filed
#    unread by name. The always-read taught frame is named, and its overrun
#    line says role "taught". Fails on the old code (BUILD_LOG 1152 and
#    before), where a tight preview read no taught frame at all.
#  User intention: Andrew: "temperatures not bars"; keep everything.
#    Muse-1135 (its view): the hole is the tight preview leaving the taught
#    side unread. BUILD_LOG 1153.
# ============================================================================
from __future__ import annotations

import time

import numpy as np

from warp2.work.side.true_image_lessons import GuaranteedOverrun, NoughtOrder, ReadBudget, TrueNought


class Concept:
    """Intention: a concept whose correction moves every truth by 0.1, taking 0.05 s so time is really spent."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1, after 0.05 s."""
        time.sleep(0.05)
        return truth + 0.1


def _truth():
    """Intention: a flat 2x2 truth."""
    return np.zeros((3, 2, 2))


def _read(budget, held, taught, beside):
    """Intention: one true-nought reading the way the preview does it, overrun lines included."""
    rows, start, lines = [], len(budget.skipped), []
    always = NoughtOrder.always_read(held, taught, beside)
    for index, (name, truth, was_taught, off) in enumerate(NoughtOrder.ordered(held, taught, beside)):
        before = budget.spent
        TrueNought().budgeted(budget, rows, Concept(), name, truth, was_taught, off, first=index in always)
        if index in always:
            lines.append(GuaranteedOverrun.line(name, NoughtOrder.role(index, held, taught),
                                                GuaranteedOverrun.over(budget, before)))
    out = TrueNought.unread(TrueNought().summed(rows, "1/1"), budget.skipped[start:], [t[0] for t in taught])
    TrueNought.beside_kept(out, NoughtOrder.guaranteed_beside(beside))
    return GuaranteedOverrun.filed(out, lines, budget, tight_test=True)


def test_a_tight_preview_still_reads_one_taught_frame():
    """Intention: no time left at all (the tight test's case): held-apart, first taught and first beside are read;
    the second taught and second beside are the named holes; the taught side is NOT 'not read'."""
    budget = ReadBudget(0.05)
    budget.took(4, 0.05, times=1)  # all the reading's time already spent
    out = _read(budget, [("held", _truth(), False, 0.2)],
                [("t1", _truth(), True, 0.3), ("t2", _truth(), True, 0.3)],
                [("b1", _truth(), False, 0.1), ("b2", _truth(), False, 0.1)])
    assert [r["frame"] for r in out["frames"]] == ["held", "t1", "b1"]
    assert [s["frame"] for s in out["left_unread"]] == ["t2", "b2"]
    assert out["taught_side_not_read"] is False and out["avg_moved_taught_bent"] is not None
    roles = {x["frame"]: x["role"] for x in out["guaranteed_over_budget"]}
    assert roles == {"held": "held-apart", "t1": "taught", "b1": "beside"}


def test_the_always_read_taught_frame_is_named():
    """Intention: the first taught frame's name, or None with no taught frame."""
    assert NoughtOrder.guaranteed_taught([("t1", None, True, 0), ("t2", None, True, 0)]) == "t1"
    assert NoughtOrder.guaranteed_taught([]) is None


def test_roles_with_and_without_taught_frames():
    """Intention: place 0 is held-apart; the place right after it is taught only when taught frames exist."""
    held = [("h", None, False, 0)]
    assert NoughtOrder.role(0, held, [("t", None, True, 0)]) == "held-apart"
    assert NoughtOrder.role(1, held, [("t", None, True, 0)]) == "taught"
    assert NoughtOrder.role(1, held, []) == "beside"
    assert NoughtOrder.role(2, held, [("t", None, True, 0)]) == "beside"
