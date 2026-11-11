# WARP2/warp2/work/side/tests/test_a_guaranteed_frame_s_overrun_has_its_own_line.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_a_guaranteed_frame_s_overrun_has_its_own_line.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (GuaranteedOverrun,
#              NoughtOrder, TrueNought, ReadBudget); numpy.
#  Description:
#    A frame the preview reads whatever the time (the held-apart frame and
#    the first never-taught beside frame) can push the true-nought reading
#    past its time. The seconds it ran over are filed on their own line, by
#    frame name and role, with the reading's counted seconds and its time
#    beside them, and said in the words. A frame that fit files 0.0; a
#    reading with no time set files None.
#  User intention: Andrew: "temperatures not bars"; keep everything.
#    Muse-1123 (its view): "file those extra seconds on their own line".
#    BUILD_LOG 1142.
# ============================================================================
from __future__ import annotations

import time

import numpy as np

from warp2.work.side.true_image_lessons import GuaranteedOverrun, NoughtOrder, ReadBudget, TrueNought


class Concept:
    """Intention: a concept whose correction moves every truth by 0.1, taking 0.2 s so time is really spent."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1, after 0.2 s."""
        time.sleep(0.2)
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
    return GuaranteedOverrun.filed(out, lines, budget)


def test_the_guaranteed_beside_frame_s_overrun_is_on_its_own_line():
    """Intention: time for the held-apart frame only; the first taught frame and the guaranteed beside frame are read
    anyway (BUILD_LOG 1140, 1153), the second taught frame is cut, and each overrun is filed on its own line, by name
    and role, with the reading's seconds and time."""
    budget = ReadBudget(0.45)
    budget.took(4, 0.2, times=1)  # 0.2 s already spent; each 2x2 frame costs ~0.2 s
    out = _read(budget, [("held", _truth(), False, 0.2)],
                [("taught", _truth(), True, 0.3), ("t2", _truth(), True, 0.3)], [("b1", _truth(), False, 0.1)])
    lines = {x["frame"]: x for x in out["guaranteed_over_budget"]}
    assert set(lines) == {"held", "taught", "b1"} and lines["b1"]["role"] == "beside"
    assert lines["taught"]["role"] == "taught" and lines["taught"]["over_seconds"] > 0.05
    assert lines["held"]["over_seconds"] == 0.0
    assert 0.05 < lines["b1"]["over_seconds"] < 0.5, lines
    assert out["reading_seconds"] == 0.45 and out["reading_spent_counted"] > 0.45
    assert [s["frame"] for s in out["left_unread"]] == ["t2"]
    assert "b1 (beside, +" in out["said"]


def test_a_guaranteed_frame_that_fit_files_zero_and_says_nothing():
    """Intention: plenty of time — each guaranteed frame files 0.0 and the words carry no overrun."""
    out = _read(ReadBudget(100.0), [("held", _truth(), False, 0.2)], [], [("b1", _truth(), False, 0.1)])
    assert [x["over_seconds"] for x in out["guaranteed_over_budget"]] == [0.0, 0.0]
    assert "read past the reading's time" not in out["said"]


def test_no_reading_time_files_none_not_zero():
    """Intention: a reading with no time set is not over and not under: its lines carry None."""
    out = _read(ReadBudget(), [("held", _truth(), False, 0.2)], [], [("b1", _truth(), False, 0.1)])
    assert [x["over_seconds"] for x in out["guaranteed_over_budget"]] == [None, None]
    assert out["reading_seconds"] is None
