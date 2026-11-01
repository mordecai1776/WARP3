# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_scale_and_placement.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_scale_and_placement.py
#  Used by   : pytest.
#  Uses      : spot/{motion,scene,config,reform,train}.py.
#  Description:
#    SCENE VERSION 11 — SCALE SPANS 1 px TO THE WHOLE CANVAS, AND THE FIGURE
#    MAY LEAVE THE FRAME.
#
#    Two of these tests guard failures that would be INVISIBLE in the data.
#
#    `test_no_wraparound` is the important one. The figure's centre can now land
#    on any pixel, so `top` and `left` are routinely negative — and numpy does
#    not raise on a negative index, it WRAPS. A raw `canvas[:, -5:19]` is an
#    empty slice and `canvas[:, -5:]` is the BOTTOM five rows, so an unguarded
#    paste puts the figure's top edge along the canvas's bottom and trains on it
#    as truth. Nothing downstream could tell: the target mask would agree with
#    the canvas, every control would pass, and the model would be learning a
#    figure torn in half and reassembled at the far edge.
#
#    `test_the_size_floor_is_one_pixel` guards the defect this version fixes.
#    Before it, `geometry_of` clamped `side = max(24, ...)`, so sizes of 0.003,
#    0.01 and 0.05 all rendered the SAME 22x22 figure. The config said the range
#    was there; the data never had it.
#  User intention (Andrew 2026-08-02):
#    "we also need to vary the scale of the training and add a finer rotation
#    and scale. The scale should go down to single pixels and go up to the whole
#    scene. It should also be able to reach all of the image."
# ============================================================================
from __future__ import annotations

import numpy as np
import pytest

from spot import motion, reform, scene, train
from spot.config import SpotConfig
from spot.determinism import counter_rng

CFG = SpotConfig()
H = motion.canvas_side(CFG)


def _motion(size, placement, figure="cube"):
    rng = counter_rng(CFG.seed, 3, "test-scale")
    return motion.Motion(size=size, placement=placement,
                         orientation=motion.draw_orientation(CFG, rng, figure),
                         colour=np.ones(CFG.channels) * 0.9, width=3.0)


# --------------------------------------------------------------------------
#  SIZE
# --------------------------------------------------------------------------

def test_the_size_floor_is_the_configured_one_not_a_hardcoded_clamp():
    """`geometry_of` once clamped `side = max(24, ...)`, so the config's floor
    was fiction below 24 px. The floor is now whatever cfg says and nothing
    else — scene_version 13 raised it to 16 px because below that every trained
    pair renders identically to its partner."""
    tiny = motion.geometry_of(CFG, "cube", _motion(1.0 / H, (0.5, 0.5)))[2]
    assert tiny == 1, "geometry_of must honour the size it is given"
    lo, _hi = motion.size_bounds(CFG)
    assert round(lo * H) == round(CFG.aug_size_min_px)


@pytest.mark.parametrize("frac", [0.005, 0.02, 0.05, 0.1, 0.5, 1.0])
def test_side_follows_the_requested_size(frac):
    _t, _l, side = motion.geometry_of(CFG, "cube", _motion(frac, (0.5, 0.5)))
    assert side == pytest.approx(max(1, round(H * frac)), abs=1)


def test_scale_reaches_the_whole_canvas():
    _t, _l, side = motion.geometry_of(CFG, "cube", _motion(1.0, (0.5, 0.5)))
    assert side == H


def test_size_is_log_uniform_across_octaves():
    """Equal weight per doubling, or the small end exists only on paper.

    Under a uniform draw over the same range, half of all samples land above
    192 px and under a tenth below 38 px.
    """
    rng = counter_rng(CFG.seed, 11, "test-scale")
    px = np.array([motion.draw_size(CFG, rng) for _ in range(8000)]) * H
    floor = CFG.aug_size_min_px
    assert px.min() < floor * 1.15 and px.max() > H * 0.9
    # every octave INSIDE the range carries real weight
    lo = floor
    while lo * 2 <= H * 0.9:
        share = ((px >= lo) & (px < lo * 2)).mean()
        assert share > 0.10, (lo, share)
        lo *= 2


def test_full_scale_is_not_a_degenerate_all_positive_target():
    """The reason the old cap existed. It does not apply to a wireframe."""
    c = _motion(1.0, (0.5, 0.5))
    _canvas, zones, _m = scene.render(CFG, "cube", 7, "test-scale", motion=c)
    frac = (scene.target_map(zones) > 0).mean()
    assert 0.0 < frac < 0.25, frac


# --------------------------------------------------------------------------
#  PLACEMENT — and the wraparound that would be silent
# --------------------------------------------------------------------------

def test_no_wraparound_when_the_figure_hangs_off_the_top_left():
    """A figure off the TOP-LEFT must not paint the BOTTOM-RIGHT.

    numpy wraps negative indices instead of raising, so this is the failure
    mode that leaves no trace anywhere in the data.
    """
    m = _motion(0.25, (0.0, 0.0))
    top, left, side = motion.geometry_of(CFG, "cube", m)
    assert top < 0 and left < 0, "fixture must actually overhang"
    _c, zones, _m = scene.render(CFG, "cube", 7, "test-scale", motion=m)
    ys, xs = np.where(zones == scene.LABEL)
    assert len(ys), "the visible part of the figure should still be drawn"
    # everything drawn must be in the top-left quadrant it actually occupies
    assert ys.max() < top + side and xs.max() < left + side
    # nothing at all in the far corner — the signature of a wrapped slice
    assert not (zones[-side:, -side:] == scene.LABEL).any()


def test_no_wraparound_on_the_bottom_right():
    m = _motion(0.25, (1.0, 1.0))
    top, left, side = motion.geometry_of(CFG, "cube", m)
    assert top + side > H and left + side > H
    _c, zones, _m = scene.render(CFG, "cube", 7, "test-scale", motion=m)
    assert not (zones[:side, :side] == scene.LABEL).any()


def test_ink_reaches_every_corner_of_the_image():
    """"It should also be able to reach all of the image." Before this version
    placement was a fraction of (canvas - side), so a corner pixel could not be
    reached by figure ink at all."""
    corner = H // 8
    hit = {"tl": False, "tr": False, "bl": False, "br": False}
    rng = counter_rng(CFG.seed, 5, "test-scale")
    for i in range(60):
        m = _motion(float(np.exp(rng.uniform(np.log(0.05), np.log(0.6)))),
                    (float(rng.random()), float(rng.random())))
        _c, z, _m = scene.render(CFG, "cube", 100 + i, "test-scale", motion=m)
        lab = z == scene.LABEL
        hit["tl"] |= lab[:corner, :corner].any()
        hit["tr"] |= lab[:corner, -corner:].any()
        hit["bl"] |= lab[-corner:, :corner].any()
        hit["br"] |= lab[-corner:, -corner:].any()
    assert all(hit.values()), hit


def test_a_centred_placement_is_still_centred():
    """0.5 must mean the middle whatever the size — the one property of the old
    placement worth keeping."""
    for frac in (0.05, 0.25, 0.75):
        top, left, side = motion.geometry_of(CFG, "cube", _motion(frac, (.5, .5)))
        assert abs((top + side / 2) - H / 2) < 2
        assert abs((left + side / 2) - H / 2) < 2


# --------------------------------------------------------------------------
#  THE PROBES STAY READABLE
# --------------------------------------------------------------------------

def test_probe_scenes_stay_in_the_readable_band():
    lo, hi = train._probe_size_range(CFG)
    for spec in train._mem_specs(CFG, "cube", "octahedron", 4):
        assert spec["size_range"] == (lo, hi)
        _c, z = scene.build(CFG, **spec)[:2]
        assert reform.read(np.where(z == scene.LABEL, 1.0, -1.0), z) is not None
        assert int((z == scene.LABEL).sum()) >= reform.MIN_PIXELS


def test_training_scenes_are_not_confined_to_the_probe_band():
    """Training must span what the probes do not."""
    small = 0
    for i in range(40):
        _c, z = scene.build(CFG, "cube", 500 + i, "test-scale",
                            no_pattern=True)[:2]
        ys, _xs = np.where(z == scene.LABEL)
        if len(ys) and (ys.max() - ys.min() + 1) < CFG.probe_size_min_scale * H:
            small += 1
    assert small > 0, "no training figure fell below the probe band"
