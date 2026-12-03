# WARP3/projects/behemoth_eye/eye/ladder/tests/test_the_retina_is_a_flower_of_life.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/tests/test_the_retina_is_a_flower_of_life.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : ladder/glimpse.py (_grid), ladder/flower.py, ladder/looks.py,
#              heads/shapes.py, eye/painter.py (Painter._laid); numpy.
#  Description:
#    A 2-D look's retina is a flower of life — a centre point, then rings of
#    6, 12, 18 ... — with as many points as the grid had; each closer level
#    is turned so its points fall between the coarser level's; only PICTURE
#    data uses it — a web link grid and other shapes keep their grid; the
#    painter lays a look's points back smoothly.
#  User intention (Andrew, muse-477, 2026-10-23): "we should do rotated flowers
#    of life from centralized points". BUILD_LOG 592.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from behemoth_eye.eye.ladder.glimpse import _grid  # noqa: E402
from behemoth_eye.eye.ladder.looks import Look  # noqa: E402


def _look(center, step, side="data"):
    return Look(side=side, channel=0, center=tuple(center), step=tuple(step), rung=0)


def test_a_two_d_look_sees_a_centre_and_rings_of_six():
    """Intention: same point count as the 8x8 grid; the first flower starts at its own centre with a ring of 6, then 12, at growing radius about it.

    (BUILD_LOG 604: since muse-552 the look has three flowers; the first
    flower's centre is no longer the look's centre but sits beside it.)
    """
    shape = Shape(2, False)
    points, window = _grid(_look((50.0, 50.0), (2.0, 2.0)), shape, flower=True)
    assert points.shape == (64, 2) and window.shape == (64,)
    r = np.sqrt(((points[:19] - points[0]) ** 2).sum(axis=1))
    assert np.allclose(r[1:7], r[1]) and np.allclose(r[7:19], r[7]) and r[7] > r[1] > 0


def test_each_closer_level_turns_between_the_coarser_points():
    """Intention: ring one of a level and of the next are not at the same angles."""
    shape = Shape(2, False)
    coarse, _ = _grid(_look((0.0, 0.0), (2.0, 2.0)), shape, flower=True)
    fine, _ = _grid(_look((0.0, 0.0), (1.0, 1.0)), shape, flower=True)
    a = np.sort(np.arctan2(coarse[1:7, 0] - coarse[0, 0], coarse[1:7, 1] - coarse[0, 1]))
    b = np.sort(np.arctan2(fine[1:7, 0] - fine[0, 0], fine[1:7, 1] - fine[0, 1]))
    assert not np.allclose(a, b, atol=1e-6)


def test_other_shapes_keep_their_grid():
    """Intention: only 2-D looks change; a 1-D look is still evenly spaced points on a line."""
    shape = Shape(1, False)
    points, _ = _grid(_look((32.0,), (1.0,)), shape)
    gaps = np.diff(points[:, 0])
    assert points.shape == (64, 1) and np.allclose(gaps, 1.0)


def test_the_painter_lays_a_flat_look_flat():
    """Intention: a look whose points all say the same value paints that value, with no grid seams."""
    from behemoth_eye.eye.painter import Painter
    painter = Painter.__new__(Painter)
    painter.channels = 3
    canvas = np.zeros((3, 32, 32))
    looks = [_look((15.5, 15.5), (4.0, 4.0))]
    values = np.full((1, 3 * 64), 0.7)
    out = painter._laid(canvas, looks, values)
    assert np.allclose(out[:, 8:24, 8:24], 0.7, atol=1e-6)


def test_a_web_link_grid_keeps_its_exact_grid():
    """Intention: without the picture flag a 2-D look is still the 8x8 grid (web cells must be read exactly)."""
    points, _ = _grid(_look((3.5, 3.5), (1.0, 1.0)), Shape(2, False))
    assert sorted(set(points[:, 0].tolist())) == [float(v) for v in range(8)]


def test_only_picture_and_video_sides_are_read_through_the_flower():
    """Intention: the cascade's reader asks for the flower for picture data and, since BUILD_LOG 2211 (Andrew
    2026-11-23 11:53: "so no. Fix it"), a video's frames - nothing else (a web link grid is read on its grid)."""
    from behemoth_eye.eye.ladder.flower import FLOWER_MODALITIES
    source = Path(__file__).resolve().parents[2].joinpath("concept_cycle.py").read_text(encoding="utf-8")
    assert source.count("flower=sees_by_flower(side.modality)") == 2
    assert FLOWER_MODALITIES == ("picture", "video")
