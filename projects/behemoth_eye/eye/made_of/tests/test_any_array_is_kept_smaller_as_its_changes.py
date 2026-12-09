# WARP3/projects/behemoth_eye/eye/made_of/tests/test_any_array_is_kept_smaller_as_its_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_any_array_is_kept_smaller_as_its_changes.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/made_of/array_changes.py, eye/made_of/video_changes.py, eye/made_of/size_check.py; numpy.
#  Description:
#    A whole-number array of any number of axes - a 3-D volume, 16-bit data - comes back to the very number from its
#    change form, and each axis chose its own count (an axis along which nothing repeats is left alone). A video of
#    bytes comes back to the very byte from its frames' picture forms. Fractions are refused by name; noise is
#    refused as not smaller.
#  User intention (Andrew, 2026-12-09 10:28): "Do the things still waiting" (video and 3-D forms).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.made_of import array_changes, video_changes  # noqa: E402
from behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw  # noqa: E402


def _ball() -> np.ndarray:
    """Intention: a smooth 3-D ball, one channel of bytes."""
    z, y, x = np.mgrid[0:20, 0:20, 0:20]
    return (255 * np.exp(-((x - 10) ** 2 + (y - 8) ** 2 + (z - 11) ** 2) / 50)).astype(np.uint8)[None]


def test_a_volume_comes_back_exactly_and_is_smaller():
    """Intention: the ball back to the very byte, in well under half its raw bytes."""
    ball = _ball()
    form = array_changes.dehydrated(ball)
    assert np.array_equal(array_changes.ArrayForm.read(form), ball) and len(form) < ball.nbytes / 2


def test_signed_wide_numbers_and_each_axis_choosing():
    """Intention: 16-bit signed rows, the same row repeated, come back; both axes are taken (the repeat and the
    flow along the row both make the changes smaller)."""
    row = np.round(np.sin(np.arange(300) / 9) * 20000).astype(np.int16)
    data = np.stack([row] * 6)[None]
    form = array_changes.ArrayForm.write(data)
    assert np.array_equal(array_changes.ArrayForm.read(form), data)
    assert all(count >= 1 for count in array_changes.ArrayForm.parts(form)[3][0])


def test_a_video_comes_back_exactly_from_its_frames():
    """Intention: a short moving gradient, (channels, rows, columns, frames) of bytes, back to the very byte."""
    y, x = np.mgrid[0:24, 0:32]
    frames = [np.stack([(x * 4 + y + 3 * t) % 256, (y * 3) % 256, (x + t) % 256]) for t in range(4)]
    video = np.stack(frames, axis=-1).astype(np.uint8)
    form = video_changes.dehydrated(video)
    assert np.array_equal(video_changes.VideoForm.read(form), video)
    changes, kept = video_changes.VideoChangeMap.of(form)
    assert changes.shape == video.shape and np.array_equal(video_changes.VideoChangeMap.video(changes, kept), video)


def test_fractions_and_noise_are_refused():
    """Intention: fractions are not taken; noise is not smaller, so not a dehydrated form."""
    with pytest.raises(ValueError):
        array_changes.ArrayForm.write(np.zeros((1, 4, 4), dtype=np.float32))
    noise = np.random.default_rng(3).integers(0, 256, (1, 20, 20, 20)).astype(np.uint8)
    with pytest.raises(NotSmallerThanRaw):
        array_changes.dehydrated(noise)
