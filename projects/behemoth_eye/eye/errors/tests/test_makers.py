# WARP3/projects/behemoth_eye/eye/errors/tests/test_makers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/tests/test_makers.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/makers.py; numpy.
#  Description:
#    Every kind of picture error is made: in the order light travels, each
#    changes the picture at its faintest strength and more at its strongest,
#    keeps the picture's size and 0..1 range, and is the same every time;
#    a few are checked against their arithmetic exactly.
#  User intention (Andrew, 2026-10-26): "we need to cover all error types".
#    BUILD_LOG 714.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.makers import BY_NAME, MAKERS  # noqa: E402


def _picture(high=48, wide=64):
    """Intention: rings, ramps and a bright patch, so every error shows."""
    yy, xx = np.mgrid[0:high, 0:wide] / np.array([high, wide])[:, None, None]
    rings = 0.5 + 0.4 * np.sin(20.0 * np.hypot(yy - 0.5, xx - 0.5))
    picture = np.stack([rings, 0.2 + 0.6 * yy, 0.2 + 0.6 * xx])
    picture[:, 5:12, 40:52] = 0.97
    return picture


def test_every_kind_in_the_order_light_travels():
    """Intention: lens first, the file, then the media going wrong; thirty-three kinds (fifteen, with "resize jaggies" now
    "nearest resize" and the other ways of scaling resolution beside it — BUILD_LOG 821 — the kinds of corruption
    after the file — BUILD_LOG 822 — and the light halo after flare — BUILD_LOG 893), no two the same."""
    names = [m.name for m in MAKERS]
    assert names[0] == "lens bending" and names[names.index("compression") + 1] == "broken data"
    assert names[-1] == "wrong width" and len(set(names)) == len(names) == 33
    assert names[names.index("flare") + 1] == "light halo"


def test_each_kind_changes_the_picture_more_as_it_gets_stronger_and_stays_a_picture():
    """Intention: faintest changes it, strongest changes it more; same size, 0..1, the same every time."""
    true = _picture()
    for maker in MAKERS:
        faint, strong = maker.make(true, maker.strengths[0]), maker.make(true, maker.strengths[-1])
        off_faint, off_strong = float(np.abs(faint - true).mean()), float(np.abs(strong - true).mean())
        assert faint.shape == true.shape and strong.min() >= -1e-9 and strong.max() <= 1 + 1e-9, maker.name
        assert 0.0 < off_faint < off_strong, (maker.name, off_faint, off_strong)
        assert np.array_equal(maker.make(true, maker.strengths[-1]), strong), maker.name


def test_some_kinds_against_their_arithmetic():
    """Intention: white balance, clipping, tone curve and vignetting are exactly their formulas."""
    true = _picture()
    assert np.allclose(BY_NAME["white balance"].make(true, 0.1)[0], np.clip(true[0] * 1.1, 0, 1))
    assert np.allclose(BY_NAME["clipping"].make(true, 0.5), np.clip(true * 1.5, 0, 1))
    assert np.allclose(BY_NAME["tone curve"].make(true, 0.3), true ** 1.3)
    corner = BY_NAME["vignetting"].make(true, 0.2)[:, 0, 0]
    assert np.allclose(corner, true[:, 0, 0] * (1 - 0.2 * 1.0))


def test_the_lens_is_a_real_lens_not_one_smooth_bend():
    """Intention (Andrew: "Then lets correct it"; BUILD_LOG 783): the lens has a second term, an off-centre middle and a
    tilt — it differs from the one smooth bend, but the main bend is still most of it; the same strength is the same lens."""
    from behemoth_eye.eye.errors.lens_bending import Bender
    true = _picture()
    real, smooth = BY_NAME["lens bending"].make(true, -0.2), Bender().bent(true, -0.2).bent
    assert not np.allclose(real, smooth)
    assert np.abs(real - smooth).mean() < np.abs(smooth - true).mean()
    assert np.array_equal(real, BY_NAME["lens bending"].make(true, -0.2))
    assert not np.allclose(real, BY_NAME["lens bending"].make(true, -0.21))


def test_every_way_of_scaling_resolution_is_its_own_kind_and_leaves_its_own_pattern():
    """Intention (Andrew, 2026-10-27: "We also need something for scaling resolution"; "Then do so"; BUILD_LOG 821): each
    resize filter, each upscaling filter, colour resolution, the sub-pixel shift and the resize chain are kinds, each
    leaving a different picture from the same truth at the same strength; resizing is by a share of the picture's own
    size, so any size works."""
    from behemoth_eye.eye.errors.makers import RESIZE_FACTORS
    names = [m.name for m in MAKERS]
    expected = ["nearest resize", "bilinear resize", "bicubic resize", "lanczos resize",
                "upscaled nearest", "upscaled bilinear", "upscaled bicubic", "upscaled lanczos", "colour resolution",
                "sub-pixel shift", "resize chain"]
    assert names[names.index("sharpening halos") + 1: names.index("compression")] == expected
    true = _picture()
    made = [BY_NAME[n].make(true, 2.0 if n != "sub-pixel shift" else 0.5) for n in expected]
    for a in range(len(made)):
        for b in range(a + 1, len(made)):
            assert not np.allclose(made[a], made[b]), (expected[a], expected[b])
    odd = np.random.default_rng(1).random((3, 37, 53))
    assert BY_NAME["bicubic resize"].make(odd, RESIZE_FACTORS[-1]).shape == odd.shape
    assert BY_NAME["sub-pixel shift"].parameters(-0.5) == (-1.0, 0.5)


def test_each_kind_of_corruption_leaves_its_own_damage():
    """Intention (Andrew, 2026-10-27: "We need to get that in there as well"; BUILD_LOG 822): broken data garbles from a
    flip on; a cut-off file is grey below where it stopped; lost blocks are filled from nearby; rows slip further down
    the picture; channels come in the wrong order; dead areas are solid or noise; a wrong width makes stripes. Each the
    same every time, any size."""
    true = _picture()
    _, high, wide = true.shape
    cut = BY_NAME["cut-off file"].make(true, 0.25)
    assert np.allclose(cut[:, -12:, :], 0.5) and np.allclose(cut[:, :36, :], true[:, :36, :])
    assert np.allclose(BY_NAME["channel mixup"].make(true, 1.0), true[[2, 1, 0]])
    slipped = BY_NAME["row slip"].make(true, 0.25)
    assert np.allclose(slipped[:, 0, :], true[:, 0, :]) and not np.allclose(slipped[:, -1, :], true[:, -1, :])
    broken = BY_NAME["broken data"].make(true, 16.0)
    assert broken.shape == true.shape and np.abs(broken - true).mean() > 0.01
    names = ["broken data", "cut-off file", "lost blocks", "row slip", "channel mixup", "dead areas", "wrong width"]
    made = [BY_NAME[n].make(true, BY_NAME[n].strengths[-1]) for n in names]
    for a in range(len(made)):
        for b in range(a + 1, len(made)):
            assert not np.allclose(made[a], made[b]), (names[a], names[b])
    odd = np.random.default_rng(4).random((3, 37, 53))
    for n in names:
        assert BY_NAME[n].make(odd, BY_NAME[n].strengths[-1]).shape == odd.shape, n


def test_the_lens_takes_its_second_term_from_a_real_measured_lens():
    """Intention (Andrew, 2026-10-28: "look for one online that was meant for it"; BUILD_LOG 835): the Lensfun database's
    measured lenses are kept as bend shapes; the lens made at a strength has the second term of one of the real lenses
    nearest its main bend, the same way round. (BUILD_LOG 886: every strength that takes a real lens's shape — about
    half; the others keep the wide spread, tested below.)"""
    import zlib

    from behemoth_eye.eye.errors.makers import NEAREST_LENSES, RATIO_MOST, REAL_SHARE, RealLenses
    real = RealLenses.shapes()
    assert real is not None and len(real) > 5000, "thousands of real lenses"
    takes = [s for s in (-0.35, -0.2, -0.1, -0.05, -0.02, 0.02, 0.05, 0.1, 0.2, 0.35)
             if np.random.default_rng(zlib.crc32(f"lens shape|{float(s):.9f}".encode("utf-8"))).random() < REAL_SHARE]
    assert len(takes) >= 2
    for strength in takes:
        k1, k2 = BY_NAME["lens bending"].lens(strength)[:2]
        near = real[np.sign(real[:, 0]) == np.sign(k1)]
        nearest = near[np.argsort(np.abs(np.abs(near[:, 0]) - abs(k1)))[:NEAREST_LENSES]]
        ratios = np.clip(nearest[:, 1] / nearest[:, 0], -RATIO_MOST, RATIO_MOST)
        assert np.isclose(ratios, k2 / k1).any(), strength


def test_both_lens_shapes_are_kept_real_and_the_wide_spread():
    """Intention (Andrew, 2026-10-28: "make sure we didnt throw out any babies in the bathwater"; "overkill is fine
    though"; BUILD_LOG 886): about half the strengths take a real lens's second term and the rest the wide spread from
    before 835 (the lens's first draw) — with real shapes alone, none did."""
    import zlib

    from behemoth_eye.eye.errors import makers
    lens = BY_NAME["lens bending"]
    strengths = np.linspace(-0.35, 0.35, 201)
    strengths = strengths[np.abs(strengths) > 1e-6]
    spread = 0
    for s in strengths:
        k1 = float(s)
        wide = k1 * np.random.default_rng(zlib.crc32(f"lens|{k1:.9f}".encode("utf-8"))).uniform(-makers.SECOND, makers.SECOND)
        spread += abs(lens.lens(k1)[1] - wide) < 1e-12
    assert 0.3 * len(strengths) < spread < 0.7 * len(strengths)
