# WARP2/warp2/work/side/tests/test_the_taught_frame_gets_its_own_pair.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_taught_frame_gets_its_own_pair.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (TrueNought, ReadBudget,
#              SameFramePair); numpy.
#  Description:
#    When a turn read a frame at a working size, the first never-taught
#    frame AND the first taught frame read at the turn's size are each read
#    again at that working size, each on its own entry (never averaged
#    together), so the taught shrink sits beside the never-taught shrink.
#    A turn whose taught side was not read at its size pairs the
#    never-taught side alone; no time left files the taught pair unread.
#  User intention: Andrew: "temperatures not bars"; keep everything; judge
#    it in place. Muse-1170 (its view): a never-taught frame alone is not a
#    fair yardstick for the taught side. BUILD_LOG 1180.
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
    """Intention: frames (name, truth, taught) read in order as the turn does, then the pairs read and filed."""
    order = [(name, truth, taught, 0.2) for name, truth, taught in frames]
    rows = []
    for index, (name, truth, taught, off) in enumerate(order):
        TrueNought().budgeted(budget, rows, Concept(), name, truth, taught, off, first=index == 0)
    out = TrueNought().summed(rows, "1/1")
    return SameFramePair.filed(out, SameFramePair().read(TrueNought(), budget, rows, order, Concept()))


def test_the_taught_frame_read_at_the_turn_size_gets_its_own_pair():
    """Intention: held (never taught) and taught 32x32 both read at 1/1, a 64x64 beside cut to 1/2: two pairs."""
    budget = ReadBudget(10.0)
    budget.took(4000, 4.0)  # 0.001 s a pixel: the two 32x32 frames are read whole, the 64x64 is cut
    out = _turn(budget, [("held", np.zeros((3, 32, 32)), False), ("taught", np.zeros((3, 32, 32)), True),
                         ("beside", np.zeros((3, 64, 64)), False)])
    pairs = out["same_frame_pair"]
    assert [(p["frame"], p["taught_bent"], p["working_size"]) for p in pairs] == [
        ("held", False, "1/2"), ("taught", True, "1/2")]
    assert all(p["read"] for p in pairs) and pairs[1]["shrink_effect"] == -0.16
    assert [r["frame"] for r in out["frames"]] == ["held", "taught"], "pairs never enter the turn-size averages"
    assert "taught taught at 1/1 moved 0.42, at 1/2 moved 0.26" in out["said"]


def test_no_taught_frame_read_whole_pairs_the_never_taught_side_alone():
    """Intention: the taught frame itself was cut, so only the never-taught pair is read."""
    budget = ReadBudget(10.0)
    budget.took(4000, 4.0)
    out = _turn(budget, [("held", np.zeros((3, 32, 32)), False), ("taught", np.zeros((3, 64, 64)), True)])
    assert [p["frame"] for p in out["same_frame_pair"]] == ["held"]


def test_the_taught_pair_with_no_time_left_is_filed_as_not_read():
    """Intention: time spent; both pairs stay named, unread entries with why — the taught one is not dropped."""
    budget = ReadBudget(10.0)
    budget.took(4000, 4.0)
    rows = [{"frame": "held", "taught_bent": False, "moved": 0.4},
            {"frame": "taught", "taught_bent": True, "moved": 0.5},
            {"frame": "beside", "taught_bent": False, "moved": 0.3, "working_size": "1/2"}]
    budget.took(100000, 10.0, times=1)
    order = [("held", np.zeros((3, 32, 32)), False, 0.2), ("taught", np.zeros((3, 32, 32)), True, 0.2),
             ("beside", np.zeros((3, 64, 64)), False, 0.2)]
    pairs = SameFramePair().read(TrueNought(), budget, rows, order, Concept())
    assert [(p["frame"], p["read"], p.get("why")) for p in pairs] == [
        ("held", False, "no time left"), ("taught", False, "no time left")]
