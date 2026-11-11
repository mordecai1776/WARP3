# WARP2/warp2/work/side/tests/test_taught_side_not_read_label.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_taught_side_not_read_label.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (TrueNought, ReadBudget);
#              numpy.
#  Description:
#    When a preview's taught frames exist but none was read for the turn's
#    reading time, the true-nought summary says "taught side not read this
#    preview" (and files taught_side_not_read), not "none had". The named
#    left_unread list stays as it was. A side that truly had no frames still
#    says "none had".
#  User intention: Andrew: keep everything; a hole is named, not hidden.
#    Muse-1105 (its view): give the empty taught side its own label.
#    BUILD_LOG 1127.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.work.side.true_image_lessons import ReadBudget, TrueNought

NOT_READ = "frames it was taught bent: taught side not read this preview"


class Concept:
    """Intention: a concept whose correction moves every truth by a fixed amount."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1."""
        return truth + 0.1


def _read(budget, frames, taught_names):
    """Intention: frames (name, truth, taught) read in order under the budget, held-apart frame first."""
    rows, start = [], len(budget.skipped)
    for index, (name, truth, taught) in enumerate(frames):
        TrueNought().budgeted(budget, rows, Concept(), name, truth, taught, 0.2, first=index == 0)
    return TrueNought.unread(TrueNought().summed(rows, "1/1"), budget.skipped[start:], taught_names)


def _spent():
    """Intention: a budget whose reading time is already used up."""
    budget = ReadBudget(10.0)
    budget.took(100, 5.0)
    return budget


def test_taught_frames_skipped_say_taught_side_not_read():
    """Intention: taught frames that exist but were all left unread are labelled as not read, not as none had."""
    out = _read(_spent(), [("held", np.zeros((3, 2, 2)), False), ("t1", np.zeros((3, 4, 5)), True)], {"t1"})
    assert NOT_READ in out["said"] and "taught bent: none had" not in out["said"]
    assert out["taught_side_not_read"] is True
    assert out["left_unread"] == [{"frame": "t1", "part": "true nought", "shape": "3x4x5"}], "the list stays"


def test_no_taught_frames_still_say_none_had():
    """Intention: a turn with no taught frames at all still says none had, with no not-read label."""
    out = _read(_spent(), [("held", np.zeros((3, 2, 2)), False), ("b", np.zeros((3, 2, 2)), False)], set())
    assert "frames it was taught bent: none had" in out["said"]
    assert out["taught_side_not_read"] is False


def test_some_taught_read_is_not_labelled_not_read():
    """Intention: when any taught frame was read the side has a reading, so no not-read label."""
    budget = ReadBudget()
    out = _read(budget, [("held", np.zeros((3, 2, 2)), False), ("t1", np.zeros((3, 2, 2)), True)], {"t1"})
    assert out["taught_side_not_read"] is False and "moved 0.1 on average" in out["said"]
