# WARP2/warp2/work/side/tests/test_true_nought_under_read_budget.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_true_nought_under_read_budget.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (TrueNought, ReadBudget);
#              numpy.
#  Description:
#    The true-nought frames of a preview now come under the turn's same
#    reading time (ReadBudget). The held-apart frame is always read. Each
#    other frame is read only if it fits, counted once at the measured cost
#    per pixel. A frame that does not fit is filed by name, part and size on
#    the reading and said in its words, never dropped silently. With no turn
#    time set every frame is read, as before.
#  User intention: Andrew: "temperatures not bars"; keep everything.
#    Muse-1103 (its view): "put them under the same read budget". BUILD_LOG 1126.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.work.side.true_image_lessons import ReadBudget, TrueNought


class Concept:
    """Intention: a concept whose correction moves every truth by a fixed amount."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1."""
        return truth + 0.1


def _truth(high, wide):
    """Intention: a flat truth of the given size."""
    return np.zeros((3, high, wide))


def _read(budget, frames):
    """Intention: frames (name, truth, taught) read in order under the budget, held-apart frame first."""
    rows, start = [], len(budget.skipped)
    for index, (name, truth, taught) in enumerate(frames):
        TrueNought().budgeted(budget, rows, Concept(), name, truth, taught, 0.2, first=index == 0)
    return TrueNought.unread(TrueNought().summed(rows, "1/1"), budget.skipped[start:])


def test_no_time_left_reads_only_the_held_apart_frame_and_files_the_rest():
    """Intention: once the reading's time is spent, only the held-apart frame is read; the rest are named holes."""
    budget = ReadBudget(10.0)
    budget.took(100, 5.0)  # the look-ahead: 0.05 s per pixel, 10 s counted (read twice) — the time is spent
    out = _read(budget, [("held", _truth(2, 2), False), ("beside", _truth(2, 2), False),
                         ("taught", _truth(4, 5), True)])
    assert [r["frame"] for r in out["frames"]] == ["held"], "the held-apart frame is always read"
    assert out["left_unread"] == [{"frame": "beside", "part": "true nought", "shape": "3x2x2"},
                                  {"frame": "taught", "part": "true nought", "shape": "3x4x5"}]
    assert "2 left unread for the reading's time: beside (3x2x2), taught (3x4x5)" in out["said"]
    assert budget.skipped[-1]["part"] == "true nought", "the turn's own budget files them too"


def test_frames_that_fit_are_read_and_counted_once():
    """Intention: with time left a frame is read and its time counted once, not twice."""
    budget = ReadBudget(1000.0)
    budget.took(4, 1.0)
    before = budget.spent
    out = _read(budget, [("held", _truth(2, 2), False), ("beside", _truth(2, 2), False)])
    assert [r["frame"] for r in out["frames"]] == ["held", "beside"]
    assert out["left_unread"] == [] and "left unread" not in out["said"]
    assert budget.pixels == 12 and budget.spent - before < 1.0, "each nought frame counted once at its own time"


def test_no_turn_time_reads_every_frame_as_before():
    """Intention: a turn with no set time (seconds None) reads every true-nought frame, as before."""
    budget = ReadBudget()
    budget.took(1, 1e9)
    out = _read(budget, [("held", _truth(2, 2), False), ("a", _truth(9, 9), False), ("b", _truth(9, 9), True)])
    assert len(out["frames"]) == 3 and out["left_unread"] == []
    assert out["avg_moved_taught_bent"] == 0.1 and out["avg_moved_never_taught"] == 0.1
