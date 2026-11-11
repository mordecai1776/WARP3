# WARP2/warp2/work/side/tests/test_a_cut_frame_is_read_at_working_size.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_a_cut_frame_is_read_at_working_size.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (TrueNought, ReadBudget,
#              WorkingSize); numpy.
#  Description:
#    A true-nought frame that does not fit the reading's time at the turn's
#    size is read again at the working size the time left can pay for (the
#    turn's own measured cost per pixel). It is filed on its own line beside
#    the turn-size frames, never in their averages, and the hole at the
#    turn's size stays named and says the working size it was read at.
#    No time left: nothing more is read, as before.
#  User intention: Andrew: "temperatures not bars"; keep everything.
#    Muse-1156/1161/1164 (its view): size from the measured budget.
#    BUILD_LOG 1175.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.work.side.true_image_lessons import ReadBudget, TrueNought


class Concept:
    """Intention: a concept whose correction moves every truth by a fixed amount."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1."""
        return truth + 0.1


def _read(budget, frames):
    """Intention: frames (name, truth, taught) read in order under the budget, held-apart frame first."""
    rows, start = [], len(budget.skipped)
    for index, (name, truth, taught) in enumerate(frames):
        TrueNought().budgeted(budget, rows, Concept(), name, truth, taught, 0.2, first=index == 0)
    return TrueNought.unread(TrueNought().summed(rows, "1/1"), budget.skipped[start:])


def test_a_frame_cut_at_the_turn_size_is_read_at_a_working_size_beside():
    """Intention: 64x64 does not fit, but the time left pays for a shrink; it is read there and filed beside."""
    budget = ReadBudget(10.0)
    budget.took(4000, 4.0)  # 0.001 s a pixel, 8 s counted, 2 s left: 64x64 (4.1 s) does not fit, 1/2 (1.0 s) does
    out = _read(budget, [("held", np.zeros((3, 4, 4)), False), ("taught", np.zeros((3, 64, 64)), True)])
    assert [r["frame"] for r in out["frames"]] == ["held"], "the turn-size averages keep turn-size frames only"
    assert out["avg_moved_taught_bent"] is None
    line = out["working_size"]
    assert [r["frame"] for r in line["frames"]] == ["taught"]
    assert line["frames"][0]["working_size"] == "1/2" and line["frames"][0]["shape"] == "3x32x32"
    assert line["frames"][0]["from_shape"] == "3x64x64" and line["avg_moved_taught_bent"] == 0.1
    assert out["left_unread"] == [{"frame": "taught", "part": "true nought", "shape": "3x64x64",
                                   "read_at_working": "1/2"}], "the hole at the turn's size stays named"
    assert "read at a working size instead" in out["said"]
    assert budget.pixels == 4000 + 16 + 32 * 32, "the working read is counted at its own pixels"


def test_no_time_left_reads_nothing_more():
    """Intention: with the time spent, the cut frame stays a plain hole, as before."""
    budget = ReadBudget(10.0)
    budget.took(5000, 5.0)
    out = _read(budget, [("held", np.zeros((3, 4, 4)), False), ("taught", np.zeros((3, 64, 64)), True)])
    assert "working_size" not in out
    assert out["left_unread"] == [{"frame": "taught", "part": "true nought", "shape": "3x64x64"}]


def test_a_frame_too_small_to_shrink_stays_a_hole():
    """Intention: a shrink that would leave fewer than 16 pixels a side is not read."""
    budget = ReadBudget(10.0)
    budget.took(100, 4.9)  # 0.049 s a pixel, 9.8 s counted, 0.2 s left: 20x20 needs a shrink to under 16
    out = _read(budget, [("held", np.zeros((3, 2, 2)), False), ("beside", np.zeros((3, 20, 20)), False)])
    assert "working_size" not in out and out["left_unread"][0]["frame"] == "beside"
