# WARP2/projects/behemoth_eye/eye/errors/tests/test_origin_step.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/tests/test_origin_step.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/origin_step.py; numpy.
#  Description:
#    For a picture moved by a known amount, the step points the right way
#    and walking it brings the origin near; it is never more than MOST; a
#    flat patch is not sure, a textured one is.
#  User intention (Andrew, 2026-10-26): "negative, should be a point of
#    origin"; "yes to both lets get this thing working". BUILD_LOG 732.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.lens_bending import _read  # noqa: E402
from behemoth_eye.eye.errors.origin_step import MOST, OriginStep  # noqa: E402


def _smooth_picture(high=48, wide=64):
    """Intention: smooth waves, so the slope is meaningful everywhere."""
    yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
    return np.stack([0.5 + 0.3 * np.sin(xx / 5.0) * np.cos(yy / 7.0), 0.5 + 0.3 * np.cos(xx / 6.0), 0.5 + 0.3 * np.sin(yy / 4.0)])


def test_walking_the_steps_finds_where_the_pixels_came_from():
    """Intention: the shown picture is the truth read 1.5 rows down and 1 column left; steps from nought walk there."""
    truth = _smooth_picture()
    yy, xx = np.mgrid[0:48, 0:64].astype(np.float64)
    shown = np.stack([_read(p, yy - 1.5, xx + 1.0) for p in truth])  # truth(p) = shown(p + (1.5, -1))
    where = np.stack([yy[8:40, 8:56].ravel(), xx[8:40, 8:56].ravel()], axis=1)
    moved = np.zeros((len(where), 2))
    for _ in range(5):
        step, sure = OriginStep().step(shown, truth, where, moved)
        assert np.abs(step).max() <= MOST + 1e-9
        moved = moved + step
    assert np.allclose(np.median(moved, axis=0), [1.5, -1.0], atol=0.1)


def test_a_flat_patch_is_not_sure_and_a_textured_one_is():
    """Intention: flat grey says nothing about where it came from; waves say a lot."""
    flat = np.full((3, 20, 20), 0.5)
    waves = _smooth_picture(20, 20)
    where = np.array([[10.0, 10.0]])
    _, sure_flat = OriginStep().step(flat, flat, where, np.zeros((1, 2)))
    _, sure_waves = OriginStep().step(waves, waves, where, np.zeros((1, 2)))
    assert sure_flat[0] < 1e-9 < sure_waves[0]
