# WARP3/warp2/work/side/tests/test_one_frame_against_one_frame.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_one_frame_against_one_frame.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (LookAhead, OneAgainstOne,
#              ONE_AGAINST_ONE, ONE_FRAME); numpy.
#  Description:
#    When a turn reads one taught frame and one control, the filing shows
#    both changes side by side and now also the plain difference (taught
#    change minus control change, in that order), labelled "one frame
#    against one frame". Both frames' sizes are filed beside it, with
#    whether they match; a mismatch is said in the words. The difference is
#    kept as-is either way. With more than one frame on a side there is no
#    one-against-one difference. Nothing else in the filing changes.
#  User intention: Andrew: "temperatures not bars"; keep everything.
#    Muse-1100 (its view): "show the difference too, beside the side-by-side
#    pair". BUILD_LOG 1124.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.work.side.true_image_lessons import ONE_AGAINST_ONE, ONE_FRAME, LookAhead, OneAgainstOne


class Concept:
    """Intention: a concept whose correction scales every truth by (1 + scale)."""

    scale = 0.0

    def correct(self, truth, high, wide):
        """Intention: the truth scaled."""
        return truth * (1.0 + self.scale)


def _held(look, concept, ahead, controls):
    """Intention: a frozen look-ahead; each frame is (name, value, (high, wide))."""
    def row(name, value, size):
        truth = np.full((3,) + tuple(size), value, dtype=np.float64)
        return {"frame": name, "truth": truth, "before": look.moved(concept, truth),
                "before_raw": look.raw(concept, truth)}
    return {"turn": 3, "size": "1/1", "rows": [row(*f) for f in ahead], "controls": [row(*f) for f in controls]}


def test_one_taught_against_one_control_files_the_plain_difference():
    """Intention: taught change minus control change, labelled one frame against one frame, sizes matched."""
    concept, look = Concept(), LookAhead()
    concept.scale = 0.1
    held = _held(look, concept, [("a", 0.1, (2, 2))], [("c", 0.2, (2, 2))])
    concept.scale = 0.05
    out = look.joined(concept, held, {"a"})
    filed = out["one_against_one"]
    # taught: 0.01 -> 0.005 (change -0.005); control: 0.02 -> 0.01 (change -0.01); difference +0.005
    assert filed["difference"] == 0.005
    assert filed["label"] == ONE_AGAINST_ONE == "one frame against one frame"
    assert filed["order"] == "taught minus control"
    assert filed["sizes_match"] is True and filed["taught_shape"] == filed["control_shape"] == "3x2x2"
    assert f"({ONE_AGAINST_ONE}): +0.005" in out["said"]
    assert "sizes differ" not in out["said"]
    assert out["pooled_label_taught"] == ONE_FRAME, "Build 1123's label is kept"
    assert "_control_one" not in out, "nothing private is filed"


def test_unlike_sizes_keep_the_difference_and_say_the_sizes():
    """Intention: frames of different sizes still file the difference as-is, with both sizes said beside it."""
    concept, look = Concept(), LookAhead()
    concept.scale = 0.1
    held = _held(look, concept, [("a", 0.1, (4, 6))], [("c", 0.2, (2, 2))])
    concept.scale = 0.05
    out = look.joined(concept, held, {"a"})
    filed = out["one_against_one"]
    assert filed["difference"] == 0.005
    assert filed["sizes_match"] is False
    assert "sizes differ (3x4x6 taught, 3x2x2 control)" in out["said"]
    assert [r["shape"] for r in out["rows"]] == ["3x4x6"] and [r["shape"] for r in out["controls"]] == ["3x2x2"]


def test_more_than_one_frame_on_a_side_has_no_one_against_one():
    """Intention: two taught frames are a group, not one frame: no plain one-against-one difference is filed."""
    concept, look = Concept(), LookAhead()
    concept.scale = 0.1
    held = _held(look, concept, [("a", 0.1, (2, 2)), ("b", 0.3, (2, 2))], [("c", 0.2, (2, 2))])
    concept.scale = 0.05
    out = look.joined(concept, held, {"a", "b"})
    assert out["one_against_one"] is None
    assert ONE_AGAINST_ONE not in out["said"]
    assert OneAgainstOne().of([], [(0.1, 0.2, "3x2x2")]) is None
    assert OneAgainstOne.said(None) == ""
