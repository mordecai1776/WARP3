"""THE SURFACE AXIS IS IN PIXELS, AND THE CROSSOVER IS A NUMBER.

v8 reported the shape ruler as null — pooled mean -0.009, t -1.0, 2 of 96 cells
under p=0.05. Split by surface band the same 96 cells read +0.113 at medium
(t +5.9, 14 cells) and -0.103 at fine (t -6.2), both growing monotonically with
depth. The pooled number was the average of a real positive and a real
negative. This file guards the axis that replaced it.

The bands were declared in CYCLES PER TILE, and the tile is the figure's
sub-frame, whose size is redrawn every scene. So the rendered period in pixels
— the thing a convolution sees against a 2-4 px stroke — was never held. That
is the defect these tests exist to prevent recurring.
"""
import numpy as np
import pytest

from spot import grade, patterns


def test_the_axis_is_log_spaced_and_spans_the_v8_bracket():
    p = patterns.SURFACE_PERIODS_PX
    assert len(p) == patterns.SURFACE_PERIOD_RUNGS
    assert p[0] == pytest.approx(patterns.SURFACE_PERIOD_MIN_PX)
    assert p[-1] == pytest.approx(patterns.SURFACE_PERIOD_MAX_PX)
    ratios = [b / a for a, b in zip(p, p[1:])]
    # 1e-3, not 1e-6: the axis is rounded to three decimals so it reads as a
    # period rather than a float, and that rounding is the only spread here.
    assert max(ratios) - min(ratios) < 1e-3, "not log-spaced"
    # v8 put the sign flip between 19.9 px and 9.4 px; the axis must not merely
    # contain that bracket, it must put rungs inside it so it can be resolved.
    assert sum(1 for x in p if 9.4 <= x <= 19.9) >= 1
    assert p[0] < 9.4 and p[-1] > 19.9


def test_a_requested_pixel_period_is_what_actually_renders():
    """The whole reason the axis moved to pixels."""
    rng = np.random.default_rng(0)
    for tile in (64, 128, 220):
        for want in patterns.SURFACE_PERIODS_PX:
            if want > tile / 2:
                continue
            _t, info = patterns.build(rng, tile, tile, family="stripes",
                                      period_px=want)
            assert info["period_px"] == pytest.approx(want, rel=1e-6), (
                f"asked {want}px on a {tile}px tile, got {info['period_px']}")


def test_the_same_period_survives_a_change_of_tile_size():
    """A band in cycles-per-tile does NOT do this, which was the bug."""
    rng = np.random.default_rng(1)
    got = [patterns.build(rng, t, t, family="checker", period_px=12.0)[1]
           for t in (48, 96, 192)]
    assert all(g["period_px"] == pytest.approx(12.0) for g in got)
    # and the frequency had to move to keep it there
    assert len({g["freq"] for g in got}) == 3


def test_period_and_frequency_cannot_both_be_given():
    rng = np.random.default_rng(2)
    with pytest.raises(ValueError):
        patterns.build(rng, 64, 64, freq=8.0, period_px=12.0)


def test_crossover_finds_the_v8_shaped_sign_flip():
    p = patterns.SURFACE_PERIODS_PX
    # negative on a fine surface, positive on a coarse one — the v8 pattern
    g = [-0.103, -0.040, 0.050, 0.113, 0.090]
    out = grade.crossover(p, g)
    assert out["grade_crossings"] == 1
    assert out["grade_crossover_low_px"] < out["grade_crossover_px"] \
        < out["grade_crossover_high_px"]


def test_a_curve_that_never_crosses_reports_no_crossover():
    """Not zero, not the nearest rung. A crossing that did not happen must be
    absent, or it becomes a number somebody averages."""
    p = patterns.SURFACE_PERIODS_PX
    assert grade.crossover(p, [0.1] * 5)["grade_crossover_px"] is None
    assert grade.crossover(p, [-0.1] * 5)["grade_crossover_px"] is None
    assert grade.crossover(p, [None] * 5)["grade_crossover_px"] is None


def test_a_wobbly_curve_declares_its_extra_crossings():
    """One crossing is a threshold. Three is a curve that should not be read
    as one, and the row has to say so rather than quietly reporting the first.
    """
    p = patterns.SURFACE_PERIODS_PX
    out = grade.crossover(p, [-0.1, 0.05, -0.02, 0.08, 0.06])
    assert out["grade_crossings"] == 3


def test_crossover_interpolates_in_log_period():
    """The axis is log-spaced and a spatial-frequency effect has no reason to
    be linear in raw pixels."""
    out = grade.crossover([10.0, 40.0], [-1.0, 1.0])
    assert out["grade_crossover_px"] == pytest.approx(20.0, rel=1e-6)


def test_a_swept_test_scene_renders_at_the_asked_period():
    """End to end through the real scene, not just the tile builder."""
    from spot import scene as scene_mod
    from spot.config import SpotConfig
    cfg = SpotConfig(image_size=16, aug_context_canvas_multiplier=6)
    for want in patterns.SURFACE_PERIODS_PX:
        _c, _z, info = scene_mod.test_scene(
            cfg, "cube", 5150, "eval-grade", period_px=want,
            return_info=True)
        assert info["period_px"] == pytest.approx(want, rel=1e-6)
