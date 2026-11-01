# WARP2/projects/behemoth_eye/eye/ladder/tests/test_three_flowers_see_each_look.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/ladder/tests/test_three_flowers_see_each_look.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : ladder/glimpse.py (_grid), ladder/flower.py, ladder/looks.py,
#              heads/shapes.py, eye/painter.py (Painter._laid); numpy.
#  Description:
#    A picture look is seen through THREE flowers of life: three centres
#    around the look's centre (their middle is the look's centre), each a
#    centre point and a ring of six, each turned to a different angle; the
#    look keeps its 64 points; the painter lays the same points back.
#  User intention (Andrew, muse-552, 2026-10-25 ~01:36 CDT): "it should have
#    at least three points ... three points with the flower on different
#    angles gains a full picture." muse-551: the flower on the way in and
#    the way out. BUILD_LOG 604.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from behemoth_eye.eye.ladder.glimpse import _grid  # noqa: E402
from behemoth_eye.eye.ladder.looks import Look  # noqa: E402

CENTRE = np.array((40.0, 40.0))


def _flowers(step=2.0):
    """Intention: the look's points cut into its flowers, by the share each flower has, as the code lays them."""
    look = Look(side="data", channel=0, center=tuple(CENTRE), step=(step, step), rung=0)
    points, window = _grid(look, Shape(2, False), flower=True)
    sizes, cut = [22, 21, 21], np.cumsum([0, 22, 21, 21])
    return points, window, [points[cut[i]:cut[i + 1]] for i in range(len(sizes))]


def _ring_angles(flower):
    """Intention: the angles of a flower's first ring of six, about its own centre, folded to one petal."""
    d = flower[1:7] - flower[0]
    return np.sort(np.mod(np.arctan2(d[:, 0], d[:, 1]), np.pi / 3.0))


def test_a_look_keeps_its_point_count():
    """Intention: every network reading a look keeps its width (64 points)."""
    points, window, _ = _flowers()
    assert points.shape == (64, 2) and window.shape == (64,)


def test_three_flower_centres_sit_around_the_look_centre():
    """Intention: three different centres, their middle is the look's centre."""
    _, _, flowers = _flowers()
    centres = np.array([f[0] for f in flowers])
    assert len({tuple(np.round(c, 6)) for c in centres}) == 3, "three distinct centres"
    assert np.allclose(centres.mean(axis=0), CENTRE), "their middle is the look's centre"


def test_each_flower_is_a_centre_and_a_ring_of_six():
    """Intention: each of the three is itself a flower: its centre, then six points at one radius about it."""
    _, _, flowers = _flowers()
    for f in flowers:
        r = np.sqrt(((f[1:7] - f[0]) ** 2).sum(axis=1))
        assert np.allclose(r, r[0]) and r[0] > 0


def test_the_three_flowers_are_on_different_angles():
    """Intention: no two flowers' rings point the same way."""
    _, _, flowers = _flowers()
    angles = [_ring_angles(f) for f in flowers]
    for i in range(3):
        for j in range(i + 1, 3):
            assert not np.allclose(angles[i], angles[j], atol=1e-6)


def test_the_painter_lays_a_flat_three_flower_look_flat():
    """Intention: the way out uses the same points — a look whose points all say one value paints that value."""
    from behemoth_eye.eye.painter import Painter
    painter = Painter.__new__(Painter)
    painter.channels = 3
    canvas = np.zeros((3, 32, 32))
    looks = [Look(side="data", channel=0, center=(15.5, 15.5), step=(4.0, 4.0), rung=0)]
    out = painter._laid(canvas, looks, np.full((1, 3 * 64), 0.7))
    assert np.allclose(out[:, 8:24, 8:24], 0.7, atol=1e-6)
