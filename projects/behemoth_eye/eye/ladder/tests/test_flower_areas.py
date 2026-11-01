# WARP2/projects/behemoth_eye/eye/ladder/tests/test_flower_areas.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/ladder/tests/test_flower_areas.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/ladder/flower_areas.py; numpy.
#  Description:
#    The flower-of-life areas: eight angles (the three, and five set off
#    them, none the same); each lattice is a true flower of life (every
#    circle passes through six neighbours' centres); a centre's value is the
#    average of the pixels in its circle; the picture made back from the
#    circles has no square grid in it, and smaller circles make it back
#    closer.
#  User intention (Andrew, 2026-10-26): "start from a flower of life. Take an
#    average from every pixel that is the center of that flower of life and
#    get from 3 angles. Then produce the picture from there." "we're adding
#    the 3 angles plus the 5 angles." BUILD_LOG 679.
# ============================================================================
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.ladder.flower_areas import (ANGLES, FIVE_ANGLES, THREE_ANGLES,  # noqa: E402
                                                  CircleAverages, FlowerLattice, FlowerPicture)


def _picture(high=48, wide=64, seed=0):
    """Intention: a small picture with soft shapes and an edge."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:high, 0:wide]
    base = 0.5 + 0.3 * np.sin(yy / 7.0) * np.cos(xx / 9.0)
    base[:, wide // 2:] += 0.2
    return np.stack([base, base * 0.8, 1.0 - base]) + rng.normal(0, 0.01, (3, high, wide))


def test_eight_angles_three_and_five_none_the_same():
    """Intention: 0, 20, 40 and 6, 18, 30, 42, 54 degrees — eight different angles inside the flower's 60."""
    degrees = sorted(round(math.degrees(a), 6) for a in ANGLES)
    assert degrees == [0, 6, 18, 20, 30, 40, 42, 54]
    assert len(THREE_ANGLES) == 3 and len(FIVE_ANGLES) == 5


def test_each_lattice_is_a_flower_of_life():
    """Intention: centres r apart on a triangular lattice — each circle passes through six neighbours' centres."""
    r = 10.0
    centres = FlowerLattice(r, math.radians(18)).centres(200, 200).astype(float)
    middle = centres[np.argmin(((centres - 100.0) ** 2).sum(axis=1))]
    d = np.sqrt(((centres - middle) ** 2).sum(axis=1))
    assert int(((d > 0) & (np.abs(d - r) <= 1.0)).sum()) == 6


def test_a_centre_takes_the_average_of_its_circle():
    """Intention: the value at a centre is the mean of the pixels inside its circle."""
    picture = _picture()
    averages = CircleAverages(4).everywhere(picture)
    yy, xx = np.mgrid[0:48, 0:64]
    inside = (yy - 20) ** 2 + (xx - 30) ** 2 <= 16
    assert np.allclose(averages[:, 20, 30], picture[:, inside].mean(axis=1), atol=1e-9)


def test_the_picture_made_back_has_no_square_grid_and_finer_circles_come_closer():
    """Intention: no box repeats in the made-back picture; radius 2 is closer to the picture than radius 6."""
    picture = _picture()
    made = {r: FlowerPicture(r).made(FlowerPicture(r).read(picture), 48, 64) for r in (2, 6)}
    off = {r: float(np.abs(made[r] - picture).mean()) for r in made}
    assert off[2] < off[6]
    grey = made[2].mean(axis=0)
    for ph, pw in ((3, 4), (4, 4), (8, 8)):
        blocks = grey[: 48 // ph * ph, : 64 // pw * pw].reshape(48 // ph, ph, 64 // pw, pw)
        same = np.abs(blocks - blocks.mean(axis=(0, 2), keepdims=True)).mean()
        assert same > 0.01, f"a {ph}x{pw} box repeats"
