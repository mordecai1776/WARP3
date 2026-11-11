# WARP2/warp2/work/side/tests/test_the_same_frame_is_read_at_both_sizes.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_same_frame_is_read_at_both_sizes.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (TrueNought, ReadBudget,
#              SameFramePair); numpy.
#  Description:
#    When a turn read any true-nought frame at a working size, one frame
#    that was read at the turn's size is read again at that working size,
#    and both moves are filed side by side with their difference (the
#    shrink effect), on their own line, never in either set of averages.
#    No working size this turn: no pair. No time left: filed as not read.
#  User intention: Andrew: "temperatures not bars"; keep everything; judge
#    it in place. Muse-1167 (its view): the same frame at both sizes, so
#    the shrink is measured on the same picture. BUILD_LOG 1177.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.work.side.true_image_lessons import ReadBudget, SameFramePair, TrueNought


class Concept:
    """Intention: a concept whose correction moves a frame by its own mean, so a shrink can change the move."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1 plus one hundredth of its side length."""
        return truth + 0.1 + high / 100.0


def _turn(budget, frames):
    """Intention: frames (name, truth, taught) read in order as the turn does, then the pair read and filed."""
    order = [(name, truth, taught, 0.2) for name, truth, taught in frames]
    rows = []
    for index, (name, truth, taught, off) in enumerate(order):
        TrueNought().budgeted(budget, rows, Concept(), name, truth, taught, off, first=index == 0)
    out = TrueNought().summed(rows, "1/1")
    return SameFramePair.filed(out, SameFramePair().read(TrueNought(), budget, rows, order, Concept()))


def test_a_frame_read_at_the_turn_size_is_read_again_at_the_working_size():
    """Intention: 64x64 is cut and read at 1/2; the held 32x32 frame (read at 1/1) is read at 1/2 too, beside."""
    budget = ReadBudget(10.0)
    budget.took(4000, 4.0)  # 0.001 s a pixel, 8 s counted: the held 32x32 (1.0 s) is always read, 64x64 cut
    out = _turn(budget, [("held", np.zeros((3, 32, 32)), False), ("taught", np.zeros((3, 64, 64)), True)])
    pair = out["same_frame_pair"]
    assert len(pair) == 1 and pair[0]["read"] is True
    assert pair[0]["frame"] == "held" and pair[0]["working_size"] == "1/2"
    assert pair[0]["moved_turn_size"] == 0.42 and pair[0]["moved_working"] == 0.26
    assert pair[0]["shrink_effect"] == -0.16
    assert [r["frame"] for r in out["frames"]] == ["held"], "the pair never enters the turn-size averages"
    assert [r["frame"] for r in out["working_size"]["frames"]] == ["taught"], "nor the working-size line"
    assert "same frame at both sizes: held at 1/1 moved 0.42, at 1/2 moved 0.26" in out["said"]


def test_no_working_size_means_no_pair():
    """Intention: a turn that read everything at its own size reads nothing more."""
    out = _turn(ReadBudget(None), [("held", np.zeros((3, 32, 32)), False), ("taught", np.zeros((3, 64, 64)), True)])
    assert "same_frame_pair" not in out and "same frame" not in out["said"]


def test_a_pair_with_no_time_left_is_filed_as_not_read():
    """Intention: the time is spent by the working read; the pair stays a named, unread entry with why."""
    budget = ReadBudget(10.0)
    budget.took(4000, 4.0)
    rows = [{"frame": "held", "taught_bent": False, "moved": 0.4},
            {"frame": "taught", "taught_bent": True, "moved": 0.3, "working_size": "1/2"}]
    budget.took(100000, 10.0, times=1)
    order = [("held", np.zeros((3, 32, 32)), False, 0.2), ("taught", np.zeros((3, 64, 64)), True, 0.2)]
    pairs = SameFramePair().read(TrueNought(), budget, rows, order, Concept())
    assert pairs == [{"frame": "held", "taught_bent": False, "working_size": "1/2", "moved_turn_size": 0.4,
                      "read": False, "why": "no time left"}]
