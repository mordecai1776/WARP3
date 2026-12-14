# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_large_picture_is_worked_a_band_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_large_picture_is_worked_a_band_at_a_time.py
#  Used by   : CHECK_FIXES.bat; the Eye's test folder.
#  Uses      : eye/made_of/picture_changes.py (Changes, PictureForm); numpy; tracemalloc.
#  Description:
#    A picture's changes are worked out, and read back, a band of rows at a time (BUILD_LOG 2928): the numbers
#    are the very same as working the whole picture at once, and the memory used is about the joined changes
#    alone, not many full-size working copies. Before, a 6928 x 9526 x 3 picture ran out of memory.
#  User intention (Andrew, 2026-12-06 17:25): "Anything that repeats we need to do the same for other modalities
#    while keeping their structures" - every picture, of any size, kept as its changes.
# ============================================================================
"""A large picture is dehydrated and read back a band of rows at a time, the same numbers, little memory."""
from __future__ import annotations

import tracemalloc

import numpy as np

from behemoth_eye.eye.made_of.picture_changes import Changes, EdgeGuess, PictureForm


def _whole(picture: np.ndarray) -> np.ndarray:
    """Intention: the changes worked out over the whole picture at once - the way it was before the bands."""
    values = picture.astype(np.int16)
    left, up, upleft = (np.zeros_like(values) for _ in range(3))
    left[:, 1:] = values[:, :-1]
    up[1:] = values[:-1]
    upleft[1:, 1:] = values[:-1, :-1]
    change = ((values - EdgeGuess.of(left, up, upleft)) % 256).astype(np.int64)
    joined = np.zeros(change.shape[:2], dtype=np.int64)
    for channel in range(change.shape[2]):
        joined = (joined << 8) | change[:, :, channel]
    return joined


def _picture(rows: int, cols: int, channels: int, seed: int) -> np.ndarray:
    """Intention: a picture with smooth parts and noise, so the guess has edges to choose between."""
    rng = np.random.default_rng(seed)
    ramp = (np.add.outer(np.arange(rows), np.arange(cols)) % 256).astype(np.int16)
    noise = rng.integers(-20, 20, size=(rows, cols, channels))
    return ((ramp[:, :, None] + noise) % 256).astype(np.uint8)


def test_bands_give_the_same_numbers_and_read_back(monkeypatch):
    """Intention: many small bands (one row, a few rows, an odd last band) give the whole-picture numbers and
    read back to the very byte."""
    for points, shape in ((7, (5, 7, 3)), (30, (23, 11, 3)), (64, (40, 17, 1)), (10 ** 9, (9, 13, 3))):
        monkeypatch.setattr(Changes, "BAND_POINTS", points)
        picture = _picture(*shape, seed=points)
        joined = Changes.of(picture)
        assert np.array_equal(joined, _whole(picture))
        assert np.array_equal(Changes.back(joined, shape[2]), picture)
        form = PictureForm.write(picture)
        assert np.array_equal(PictureForm.read(form), picture)


def test_a_large_picture_takes_about_its_joined_changes_in_memory(monkeypatch):
    """Intention: with bands of a few rows, working out and reading back a picture needs well under twice its
    joined changes beyond what it is given - before, it needed many full-size copies at once."""
    monkeypatch.setattr(Changes, "BAND_POINTS", 8192)
    picture = _picture(400, 600, 3, seed=1)
    joined_bytes = 400 * 600 * 8
    tracemalloc.start()
    try:
        joined = Changes.of(picture)
        _, peak_of = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        before, _ = tracemalloc.get_traced_memory()
        back = Changes.back(joined, 3)
        _, peak_back = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert np.array_equal(back, picture)
    assert peak_of < 1.5 * joined_bytes, peak_of
    assert peak_back - before < 1.5 * joined_bytes, (peak_back, before)
