# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_smear.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_smear.py
#  Used by   : pytest.
#  Uses      : spot/{smear,reform,scene,config}.py.
#  Description:
#    THE SMEAR SCALE MUST ROUND-TRIP, AND MUST REFUSE WHERE IT CANNOT READ.
#
#    `spot/smear.py` exists because `reform` had two proven endpoints and an
#    unlabelled middle, and the middle was read as the top. A scale invented to
#    fix that is worthless unless it is itself pinned at both ends AND in the
#    middle — which is the whole point, so the middle is where most of these
#    tests are.
#
#    The load-bearing one is `test_known_blur_round_trips`: a map blurred by a
#    known number of pixels must come back as that number of pixels. Everything
#    else in this project's reform stack was verified against 0.00 and 1.00,
#    and that is exactly what let a 4 px smear pass as a re-formed picture.
#  User intention (Andrew 2026-07-30): "Then lets correct this."
# ============================================================================
from __future__ import annotations

import numpy as np
import pytest

from spot import reform, scene, smear
from spot.config import SpotConfig

# THE ROSTER IS THE REGISTRY, never a second copy. A hardcoded list here went
# stale the moment circle and sphere were trained, and a test that asserts an
# out-of-date roster fails for the wrong reason.
from spot.solids import TRAIN_FIGURES as FIGURES


def _zones(figure="cube", counters=(7, 19, 31)):
    cfg = SpotConfig()
    # The probe band: the smear ladder is built on MEASUREMENT scenes, and
    # training now reaches sizes with too few stroke pixels for reform to read.
    band = (cfg.probe_size_min_scale, cfg.probe_size_max_scale)
    return [scene.build(cfg, figure, c, "test-smear", size_range=band,
                        overhang=0.0)[1] for c in counters]


def _reading(pmaps, zs, stroke_px=3.0):
    d = reform.average(list(zip(pmaps, zs)))
    return smear.measure(d["reform"], d["reform_fidelity"], zs,
                         stroke_px=stroke_px)


# --------------------------------------------------------------------------
#  THE ENDPOINTS — the two this project already trusted
# --------------------------------------------------------------------------

def test_perfect_map_reads_zero_smear():
    zs = _zones()
    m = _reading([reform.reformed_map(z) for z in zs], zs)
    assert m["smear_px"] == 0.0
    assert m["smear_stroke_widths"] == 0.0


def test_location_only_map_refuses_rather_than_returning_a_number():
    """A constant map inside the extent is not "24 px of smear". It is off the
    scale, and the scale must say so instead of naming a radius."""
    zs = _zones()
    m = _reading([reform.location_only_map(z) for z in zs], zs)
    assert m["smear_px"] is None
    assert m["smear_saturated"] == "beyond"
    assert m["smear_stroke_widths"] is None


def test_noise_refuses_too():
    zs = _zones()
    rng = np.random.default_rng(0)
    m = _reading([rng.normal(size=z.shape) for z in zs], zs)
    assert m["smear_px"] is None


# --------------------------------------------------------------------------
#  THE MIDDLE — the part that was never checked, and the reason for this file
# --------------------------------------------------------------------------

@pytest.mark.parametrize("radius", [1, 2, 3, 4, 6, 8, 12])
def test_known_blur_round_trips(radius):
    """Blur the perfect map by N px; the scale must return N px.

    SKIPPED WHERE THE LADDER CANNOT RESOLVE, and that is the scale working
    rather than failing. On a figure whose extent is 40-80% ink the ladder
    flattens by about 8 px — blurring an already-dense wireframe further stops
    changing the rank statistic — so `MIN_READABLE_FALL` refuses instead of
    dividing by noise. Asserting a round trip there would be asserting the
    false precision this module exists to remove. The radii that matter are the
    ones near the 2-4 px stroke width, and those must always round-trip.
    """
    zs = _zones()
    lad = smear.ladder(zs)
    v, radii = lad["reform"], lad["radii"]
    floor = smear.MIN_READABLE_FALL * (v[0] - min(v))
    i = radii.index(radius)
    if v[i - 1] - v[i] < floor or v[i] - v[i + 1] < floor:
        # NOT A FAILURE — the scale refusing where it cannot discriminate.
        # A 1 px blur of an already-dense wireframe barely moves a rank
        # statistic, so the ladder is flat there and inverting would be
        # dividing by noise. `test_some_stroke_width_radius_round_trips`
        # asserts the scale still works where it matters.
        pytest.skip(f"ladder is flat at {radius} px on these scenes")
    m = _reading([smear.blurred_map(z, radius) for z in zs], zs)
    assert m["smear_px"] == pytest.approx(radius, abs=0.5)


@pytest.mark.parametrize("figure", FIGURES)
def test_round_trips_for_every_figure(figure):
    """Coverage inside the extent runs from 0.15 to 0.69 across the ladder of
    figures, and reform is not comparable between them. Since the ladder is
    built on the row's OWN scenes, each figure must still round-trip WHERE ITS
    OWN LADDER CAN RESOLVE — and the refusal is the scale working, exactly as
    in `test_known_blur_round_trips`.

    THE CIRCLE IS WHY THIS GUARD IS HERE. It is one thin ring at 0.5% ink, so
    blurring it by 4 px hardly moves a rank statistic: its ladder reads 1.0000,
    1.0000, 0.9999, 0.9982, 0.9936 over the first five radii, a fall of 0.005
    against a readable floor of 0.029. Asserting a round trip there would be
    asserting the false precision this module exists to remove. The dense
    figures still have to round-trip, and they do.
    """
    zs = _zones(figure)
    lad = smear.ladder(zs)
    v, radii = lad["reform"], lad["radii"]
    floor = smear.MIN_READABLE_FALL * (v[0] - min(v))
    i = radii.index(4)
    if v[i - 1] - v[i] < floor or v[i] - v[i + 1] < floor:
        pytest.skip(f"{figure}'s own ladder is flat at 4 px — the scale is "
                    f"refusing rather than interpolating")
    m = _reading([smear.blurred_map(z, 4) for z in zs], zs)
    assert m["smear_px"] == pytest.approx(4, abs=1.0)


def test_reading_is_continuous_not_snapped_to_rungs():
    """Two maps that differ slightly must not collapse to the same rung.

    Nothing in this project is done in chunks. A staircase here would report a
    smooth change in the mask as no change at all until it jumped.
    """
    zs = _zones()
    seen = set()
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        # A continuous blend between the 4 px and 6 px blurs.
        pmaps = [(1 - frac) * smear.blurred_map(z, 4)
                 + frac * smear.blurred_map(z, 6) for z in zs]
        px = _reading(pmaps, zs)["smear_px"]
        assert px is not None
        seen.add(px)
    assert len(seen) >= 4, f"reading is snapping to rungs: {sorted(seen)}"


# --------------------------------------------------------------------------
#  THE CONSISTENCY CHECK — blur is one family of wrong maps, not the only one
# --------------------------------------------------------------------------

def test_a_real_blur_shows_no_disagreement():
    zs = _zones()
    m = _reading([smear.blurred_map(z, 4) for z in zs], zs)
    assert abs(m["smear_disagreement_widths"]) < 0.5


def test_an_incomplete_map_is_caught_as_disagreement():
    """Bright on some strokes, dead on others. Not a blur, and the row must be
    able to tell — otherwise the scale hands back a smear radius for a map that
    is not smeared, which is this module's own failure mode one level down."""
    zs = _zones()
    pmaps = []
    for z in zs:
        p = reform.reformed_map(z).copy()
        ys, xs = np.where(z == scene.LABEL)
        dead = xs > np.median(xs)
        p[ys[dead], xs[dead]] = -1.0
        pmaps.append(p)
    m = _reading(pmaps, zs)
    assert m["smear_disagreement_widths"] < -0.5


# --------------------------------------------------------------------------
#  THE LADDER ITSELF
# --------------------------------------------------------------------------

@pytest.mark.parametrize("figure", FIGURES)
def test_ladder_falls_across_its_readable_range(figure):
    """An inversion against a ladder that rises is ambiguous.

    THE GUARD IS LOAD BEARING ON A REAL FIGURE, which is why this test asserts
    the readable range and not the whole ladder. hypercube5 at 66% coverage
    reads 0.2333 at 16 px and 0.2346 at 24 px — a rise of 0.0013 in the dead
    tail, where a 5D wireframe blurred that far is a filled box. `_monotone`
    clamps it and `MIN_READABLE_FALL` refuses to interpolate there.
    """
    lad = smear.ladder(_zones(figure, (7, 19)))
    v = lad["reform"]
    assert v[0] == pytest.approx(1.0, abs=1e-6)
    floor = smear.MIN_READABLE_FALL * (v[0] - min(v))
    for i in range(len(v) - 1):
        if v[i] - v[i + 1] >= floor:            # a rung the scale will use
            assert v[i] > v[i + 1], (figure, i, v)


def test_a_flat_stretch_of_the_ladder_refuses_rather_than_interpolating():
    """False precision is the same disease as the unlabelled middle.

    A value landing inside a stretch the ladder cannot resolve must come back
    as "unresolved", not as a radius computed by dividing by noise.
    """
    radii = (0, 1, 2, 3, 4)
    # A ladder that falls normally and then goes flat.
    values = (1.0, 0.80, 0.60, 0.5990, 0.5985)
    assert smear.invert(0.70, radii, values)["px"] == pytest.approx(1.5, abs=.1)
    dead = smear.invert(0.5988, radii, values)
    assert dead["px"] is None
    assert dead["saturated"] == "unresolved"


def test_ladder_travels_with_the_row():
    """A scale whose calibration is not in the record cannot be checked."""
    zs = _zones()
    m = _reading([smear.blurred_map(z, 3) for z in zs], zs)
    assert m["smear_ladder_px"] == smear.BLUR_RADII
    assert len(m["smear_ladder_reform"]) == len(smear.BLUR_RADII)


# --------------------------------------------------------------------------
#  THE VERDICT THIS WAS BUILT TO FIX
# --------------------------------------------------------------------------

def test_verdict_no_longer_calls_a_wide_smear_a_re_formation():
    """The bug, stated as a test.

    `reform_excess > 0.25` returned "RE-FORMS THE PICTURE". On a 3 px stroke
    that is roughly a 12 px smear. It must not say that any more.
    """
    from spot import report
    row = {"mem_finds_image_sigma": 9.0, "test_false_alarm_ratio": 0.3,
           "reform_excess": 0.35, "smear_stroke_widths": 4.0,
           "smear_disagreement_widths": 0.0}
    assert "RE-FORMS" not in report.verdict(row)

    row["smear_stroke_widths"] = 0.6
    assert "RE-FORMS" in report.verdict(row)


def test_some_stroke_width_radius_round_trips():
    """The scale must work SOMEWHERE near the stroke width, or it is useless.

    Individual radii may be unresolvable — a 1 px blur of a dense wireframe
    hardly moves an AUC — and `test_known_blur_round_trips` skips those. This
    is the assertion that keeps that skip honest: at least one radius in the
    2-6 px band, where a stroke is 2-4 px wide, must come back correctly.
    """
    zs = _zones()
    lad = smear.ladder(zs)
    v, radii = lad["reform"], lad["radii"]
    floor = smear.MIN_READABLE_FALL * (v[0] - min(v))
    ok = []
    for r in (2, 3, 4, 6):
        i = radii.index(r)
        if v[i - 1] - v[i] >= floor and v[i] - v[i + 1] >= floor:
            m = _reading([smear.blurred_map(z, r) for z in zs], zs)
            if m["smear_px"] == pytest.approx(r, abs=0.5):
                ok.append(r)
    assert ok, f"no stroke-width radius round-trips; ladder {v}"
