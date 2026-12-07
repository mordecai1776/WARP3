# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_picture_is_kept_smaller_as_its_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_picture_is_kept_smaller_as_its_changes.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/made_of/picture_changes.py, size_check.py (NotSmallerThanRaw); numpy.
#  Description:
#    The picture form reads back to the very byte (colour, grey, odd shapes), a picture with smooth parts comes out
#    smaller than its raw bytes and passes the size check, pure noise does not pass it, and only byte pictures are
#    taken.
#  User intention (Andrew, 2026-12-06 17:01): a form that does not make things smaller is not a dehydrated form.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.made_of.picture_changes import BytesSmaller, PictureForm, dehydrated  # noqa: E402
from behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw  # noqa: E402


def _smooth(rows: int, cols: int, channels: int) -> np.ndarray:
    """Intention: a picture like a real one - gradients and a few edges."""
    y, x = np.mgrid[0:rows, 0:cols]
    layers = [((x * 3 + y * (c + 1)) // 2 + (x > cols // 2) * 40) % 256 for c in range(channels)]
    return np.stack(layers, axis=2).astype(np.uint8)


@pytest.mark.parametrize("shape", [(17, 23, 3), (1, 9, 3), (9, 1, 3), (12, 12, 1), (8, 5, 4)])
def test_a_picture_reads_back_to_the_very_byte(shape):
    """Intention: every shape and channel count comes back exactly."""
    rng = np.random.default_rng(3)
    picture = rng.integers(0, 256, size=shape, dtype=np.uint8)
    assert np.array_equal(PictureForm.read(PictureForm.write(picture)), picture)


def test_a_grey_picture_comes_back_with_its_one_channel():
    """Intention: a two-dimensional picture is kept as one channel."""
    picture = _smooth(20, 30, 1)[:, :, 0]
    assert np.array_equal(PictureForm.read(PictureForm.write(picture))[:, :, 0], picture)


def test_a_smooth_picture_is_smaller_and_passes():
    """Intention: what changes little is kept in little."""
    picture = _smooth(64, 80, 3)
    check = BytesSmaller.of(picture.nbytes, len(dehydrated(picture)))
    assert check["smaller"] and check["share"] < 0.5


def test_noise_does_not_pass_the_size_check():
    """Intention: nothing repeats in noise, so it is not made smaller and is not called dehydrated."""
    picture = np.random.default_rng(5).integers(0, 256, size=(32, 32, 3), dtype=np.uint8)
    assert not BytesSmaller.of(picture.nbytes, len(PictureForm.write(picture)))["smaller"]
    with pytest.raises(NotSmallerThanRaw):
        dehydrated(picture)


def test_only_byte_pictures_are_taken():
    """Intention: a picture of another kind is refused, said."""
    with pytest.raises(ValueError):
        PictureForm.write(np.zeros((4, 4, 3), dtype=np.float32))
