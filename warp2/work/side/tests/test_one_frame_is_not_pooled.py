# WARP2/warp2/work/side/tests/test_one_frame_is_not_pooled.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_one_frame_is_not_pooled.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (LookAhead, PooledChange,
#              ONE_FRAME); numpy.
#  Description:
#    Since Build 1121 a full-size turn may read only one look-ahead frame and
#    one control. A "pooled" number over one frame is just that frame's own
#    change wearing a group's name. Each group now files what its number
#    stands on: "one frame, not pooled" for one frame, "pooled over N
#    frames" for more, nothing for none. The sentence says it too. The
#    numbers themselves are unchanged.
#  User intention: Andrew: "temperatures not bars"; keep everything.
#    Muse-1098 (its view): "label the group 'one frame, not pooled'".
#    BUILD_LOG 1123.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.work.side.true_image_lessons import ONE_FRAME, LookAhead, PooledChange


class Concept:
    """Intention: a concept whose correction scales every truth by (1 + scale)."""

    scale = 0.0

    def correct(self, truth, high, wide):
        """Intention: the truth scaled."""
        return truth * (1.0 + self.scale)


def _held(look, concept, ahead, controls):
    """Intention: a frozen look-ahead with the named frames read before teaching."""
    def row(name, value):
        truth = np.full((3, 2, 2), value, dtype=np.float64)
        return {"frame": name, "truth": truth, "before": look.moved(concept, truth),
                "before_raw": look.raw(concept, truth)}
    return {"turn": 3, "size": "1/1", "rows": [row(n, v) for n, v in ahead],
            "controls": [row(n, v) for n, v in controls]}


def test_a_group_of_one_frame_is_labelled_not_pooled():
    """Intention: one taught frame and one control: each group says "one frame, not pooled", on its field and in
    its sentence; the number is still that frame's own change."""
    concept, look = Concept(), LookAhead()
    concept.scale = 0.1
    held = _held(look, concept, [("a", 0.1)], [("c", 0.2)])
    concept.scale = 0.05
    out = look.joined(concept, held, {"a"})
    assert out["pooled_label_taught"] == ONE_FRAME == "one frame, not pooled"
    assert out["pooled_label_control"] == ONE_FRAME
    assert out["pooled_label_not_reached"] is None, "an empty group has no label"
    assert out["pooled_change_taught"] == -0.5, "the number is kept"
    assert f"taught (1, {ONE_FRAME})" in out["said"]
    assert f"frames on, {ONE_FRAME})" in out["control_said"]


def test_a_group_of_several_frames_says_how_many_it_pools():
    """Intention: two or more frames are a pooled group, and say over how many; no "not pooled" words."""
    concept, look = Concept(), LookAhead()
    concept.scale = 0.1
    held = _held(look, concept, [("a", 0.1), ("b", 0.3)], [("c", 0.2), ("d", 0.4)])
    concept.scale = 0.05
    out = look.joined(concept, held, {"a", "b"})
    assert out["pooled_label_taught"] == "pooled over 2 frames"
    assert out["pooled_label_control"] == "pooled over 2 frames"
    assert ONE_FRAME not in out["said"]


def test_the_label_is_a_reading_only():
    """Intention: the label counts frames and nothing else."""
    assert PooledChange.label([]) is None
    assert PooledChange.label([(0.1, 0.2)]) == ONE_FRAME
    assert PooledChange.label([(0.1, 0.2), (0.3, 0.1), (0.2, 0.2)]) == "pooled over 3 frames"
