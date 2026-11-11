# WARP2/warp2/work/side/tests/test_blender_frames_are_routed_bent_and_clean.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_blender_frames_are_routed_bent_and_clean.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (BlenderRouted),
#              projects/behemoth_eye/eye/picture_head/routed.py,
#              projects/behemoth_eye/eye/heads (Heads); numpy, PIL.
#  Description:
#    Each fixed Blender faint frame goes through the whole head twice — the
#    bent picture its lesson shows (at truth size) and the clean truth —
#    each with its routed rows, labelled; what the bend moved on the first
#    step is bent share minus clean share; a frame that cannot be had says
#    so; no head means nothing routed.
#  User intention: Muse-1039/1042 and Claude-257 (2026-11-01): "Route both,
#    for each of the five frames"; the clean row is the "nothing done"
#    control. BUILD_LOG 1061.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from PIL import Image

from projects.behemoth_eye.eye.heads import Heads
from projects.behemoth_eye.eye.picture_head.through import MADE_TRUE
from warp2.work.side.true_image_lessons import BlenderRouted


class BrightLayer:
    """Intention: shares that follow how bright the picture is, so a bent picture and its truth differ."""

    def __init__(self) -> None:
        self.pair, self.last = object(), 0.5
        self.shares = lambda state: {"lens": state, "noise": 1.0 - state}


class FakeActivation:
    def __init__(self) -> None:
        self.layer = BrightLayer()
        self.state = SimpleNamespace(of=lambda picture: round(float(np.mean(picture)), 4))

    def kinds(self):
        return ["lens", "noise"]

    def activates(self, picture, fired=()):
        return ["lens"]


class FakeHead:
    """Intention: a head that asks its layer once per picture and keeps one step, and whose order a check must keep."""

    def __init__(self) -> None:
        self.activation, self.passed = FakeActivation(), {"lens"}
        self.parts, self.book = {"lens": 1}, SimpleNamespace(pairs={"lens": 1})
        self.seen = []

    def through(self, eye, taken, reality=False, quiet=True):
        self.seen.append((taken.metadata.origin.extra.get("routed"), taken.data.shape))
        self.activation.activates(taken.data, set())
        meta = SimpleNamespace(origin=SimpleNamespace(extra={MADE_TRUE: [
            {"kind": "lens", "away before": 0.5, "away after": 0.2, "tried": {"lens": 0.2}}]}))
        return SimpleNamespace(metadata=meta)


class FakeWell:
    """Intention: a lesson whose shown picture is the truth made smaller and darker (the bend)."""

    def lesson(self, place, truth, name):
        return SimpleNamespace(kind="lens bending", strength=0.3, shown=truth[:, ::2, ::2] * 0.5)


def _photo(tmp_path, name):
    where = tmp_path / f"{name}.png"
    Image.fromarray(np.full((32, 48, 3), 200, dtype=np.uint8)).save(where)
    return where


def _concepts(head):
    eye = SimpleNamespace(picture_head=head, heads=Heads())
    return SimpleNamespace(eye=lambda: eye)


def test_each_frame_is_routed_bent_and_clean_with_what_the_bend_moved(tmp_path):
    """Intention: two routes per frame, labelled, both at truth size; the bend moved 'lens' down and 'noise' up."""
    head = FakeHead()
    chosen = [(_photo(tmp_path, "sphere"), None, "blender/sphere"), (None, None, "blender/cube")]
    out = BlenderRouted().of(_concepts(head), FakeWell(), None, chosen, 0)
    sphere, cube = out["frames"]
    assert cube == {"frame": "blender/cube", "had": False}
    assert sphere["had"] and sphere["kind"] == "lens bending"
    assert sphere["bent"]["frame"] == "blender/sphere (bent)" and sphere["clean"]["frame"] == "blender/sphere (clean)"
    assert [label for label, _ in head.seen] == ["bent", "clean"]
    assert head.seen[0][1] == head.seen[1][1] == (3, 32, 48)
    assert sphere["bent"]["steps_kept"] == 1 and sphere["clean"]["rows"][0]["kept"]["kind"] == "lens"
    assert sphere["bend_moved"]["lens"] < 0 < sphere["bend_moved"]["noise"]
    assert "1 of 2" in out["said"]


def test_no_head_routes_nothing():
    """Intention: with no picture head this turn the record says so and routes nothing."""
    out = BlenderRouted().of(None, FakeWell(), None, [], 0)
    assert out["frames"] == [] and "nothing routed" in out["said"]


def test_a_route_with_no_step_moves_nothing():
    """Intention: when either route never asked the layer, what the bend moved is None."""
    assert BlenderRouted().moved({"rows": []}, {"rows": [{"kinds": []}]}) is None
