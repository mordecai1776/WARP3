# WARP2/warp2/work/side/tests/test_each_frame_s_gap_is_filed.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_each_frame_s_gap_is_filed.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (FrameGaps, the turn).
#  Description:
#    Each turn files, per kind, the real head's gap on each frame it was
#    taught (corrected minus shown), how many frames beat and lost, the
#    median gap and the worst frames, beside the kind's real share and
#    rung, so a stuck rung reads as the step's strength (loses on all
#    frames alike) or a few hard frames. A reading only: nothing else in
#    progress changes.
#  User intention: Andrew: a self-test is a measure and a store, never a
#    direction. Muse-1062 (its view): "for lens bending and flare real-head
#    rows, file the gap (corrected minus shown) split by frame, beside the
#    share and the rung." BUILD_LOG 1086.
# ============================================================================
from __future__ import annotations

import copy
import inspect

from warp2.work.side import true_image_lessons
from warp2.work.side.true_image_lessons import FrameGaps


def _row(frame: str, shown: float, corrected: float, **more) -> dict:
    """Intention: one flare lesson row with both readings."""
    return {"kind": "flare", "head": "real", "frame": frame, "off_shown": shown, "off_corrected": corrected, **more}


def _progress() -> dict:
    """Intention: flare real rows - two frames beat, one lost badly; a nothing-to-see row, a not-real row and a row
    another learner took are left out; the place at rung 1 and the share filed beside."""
    rows = [_row("a", 0.05, 0.04), _row("b", 0.05, 0.03), _row("c", 0.02, 0.06),
            _row("d", 0.01, 0.09, nothing_to_see=True), _row("e", 0.01, 0.09, learned=False),
            {**_row("f", 0.01, 0.09), "head": "not real"}]
    return {"results": rows, "places": {"flare": {"rung": 1, "streak": 0}}, "rung": 1, "streak": 0,
            "head_share": {"kinds": {"flare": {"real_share": 0.8}}}}


def test_each_frames_gap_is_filed_beside_share_and_rung():
    """Intention: per-frame gaps of counted real rows, beat/lost, median and worst, with share and rung beside."""
    flare = FrameGaps().file(_progress())["kinds"]["flare"]
    assert flare["by_frame"] == {"a": -0.01, "b": -0.02, "c": 0.04}
    assert (flare["frames"], flare["beat"], flare["lost"]) == (3, 2, 1)
    assert flare["median_gap"] == -0.01
    assert flare["worst"] == [{"frame": "c", "gap": 0.04}]
    assert flare["real_share"] == 0.8 and flare["real_rung"] == 1


def test_the_gaps_are_a_reading_only():
    """Intention: filing the gaps changes nothing but progress["frame_gaps"] - no rung, streak, place or row."""
    progress = _progress()
    before = copy.deepcopy(progress)
    FrameGaps().file(progress)
    progress.pop("frame_gaps")
    assert progress == before


def test_the_turn_files_the_gaps():
    """Intention: the picture turn files the gaps each time, after the head share."""
    source = inspect.getsource(true_image_lessons)
    turn = source.split("class FrameGaps")[1]
    assert turn.index("HeadShare().file(progress)") < turn.index("FrameGaps().file(progress)")
