# WARP3/projects/behemoth_eye/eye/errors/tests/test_picture_reading.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/tests/test_picture_reading.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/picture_reading.py, eye/errors/makers.py; numpy.
#  Description:
#    The same width at any size; a barrel and a pincushion bend read
#    differently; the metadata room is empty and flagged off without
#    metadata, filled and flagged on with it.
#  User intention (Andrew, 2026-10-27): "We should have an option to read
#    metadata for all of this". BUILD_LOG 803.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.makers import BY_NAME  # noqa: E402
from behemoth_eye.eye.errors.picture_reading import METADATA, WIDTH, PictureWide  # noqa: E402


def _blobs(high, wide, turn):
    """Intention: soft coloured blobs at random places."""
    rng = np.random.default_rng(turn)
    yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
    out = np.zeros((3, high, wide))
    for _ in range(60):
        cy, cx, size = rng.uniform(0, high), rng.uniform(0, wide), rng.uniform(1, 3)
        out += rng.uniform(-0.4, 0.4, 3)[:, None, None] * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * size * size))
    return np.clip(0.5 + out, 0.0, 1.0)


def test_the_same_width_at_any_size_and_a_barrel_reads_unlike_a_pincushion():
    """Intention: WIDTH numbers for any size; the ring numbers of a strong barrel and a strong pincushion differ."""
    reading = PictureWide()
    for size in ((40, 56), (97, 61), (128, 192)):
        assert tuple(reading.of(_blobs(*size, 0)).shape) == (WIDTH,)
    true = _blobs(96, 128, 1)
    barrel = reading.of(BY_NAME["lens bending"].make(true, -0.35)).numpy()
    pincushion = reading.of(BY_NAME["lens bending"].make(true, 0.35)).numpy()
    assert np.abs(barrel[:15] - pincushion[:15]).max() > 0.1


def test_the_metadata_room_is_empty_without_metadata_and_filled_with_it():
    """Intention: no metadata — the room is nought and its flag off; with it — filled and the flag on."""
    plain = PictureWide().of(_blobs(40, 56, 2)).numpy()
    assert np.all(plain[-METADATA - 1:] == 0.0)
    told = PictureWide().of(_blobs(40, 56, 2), metadata=[0.5, -0.25]).numpy()
    assert told[-METADATA - 1] == 0.5 and told[-METADATA] == -0.25 and told[-1] == 1.0
