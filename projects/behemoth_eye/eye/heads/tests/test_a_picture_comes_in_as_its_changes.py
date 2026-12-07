# WARP3/projects/behemoth_eye/eye/heads/tests/test_a_picture_comes_in_as_its_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/tests/test_a_picture_comes_in_as_its_changes.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/heads (Heads, Metadata), eye/heads/picture_changes_reader.py, eye/made_of/picture_changes.py,
#              eye/made_of/size_check.py (NotSmallerThanRaw), eye/dehydrated_only.py (hold); numpy.
#  Description:
#    A picture's dehydrated form comes in by its own head as its changes - signed, channels first, in the picture's
#    own rows and columns - a form that is not smaller than its picture is refused at the head, and an Eye started
#    on the dehydrated form takes this kind while still refusing a plain picture.
#  User intention (Andrew, 2026-12-06 17:25): "Anything that repeats we need to do the same for other modalities
#    while keeping their structures".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.dehydrated_only import MARK, hold  # noqa: E402
from behemoth_eye.eye.heads import Heads, Metadata  # noqa: E402
from behemoth_eye.eye.heads.picture_changes_reader import PICTURE_CHANGES  # noqa: E402
from behemoth_eye.eye.made_of.picture_changes import Changes, PictureForm, dehydrated  # noqa: E402
from behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw  # noqa: E402


def _smooth() -> np.ndarray:
    """Intention: a picture like a real one - gradients and an edge."""
    y, x = np.mgrid[0:24, 0:32]
    return np.stack([((x * 3 + y * (c + 1)) // 2 + (x > 16) * 40) % 256 for c in range(3)], axis=2).astype(np.uint8)


def test_the_head_gives_the_changes_in_the_pictures_own_shape():
    """Intention: channels first, rows and columns kept, each value the signed change the form keeps."""
    picture = _smooth()
    data, meta = Heads().readers[PICTURE_CHANGES].read(dehydrated(picture))
    assert data.shape == (3, 24, 32) and data.dtype == np.int8 and meta.modality == PICTURE_CHANGES
    joined = Changes.of(picture)
    first = ((joined >> 16) & 255).astype(np.uint8).view(np.int8)
    assert np.array_equal(data[0], first)


def test_a_form_not_smaller_than_its_picture_is_refused_at_the_head():
    """Intention: noise written this way is larger than itself, so it cannot come in by this head either."""
    noise = np.random.default_rng(2).integers(0, 256, size=(16, 16, 3), dtype=np.uint8)
    with pytest.raises(NotSmallerThanRaw):
        Heads().readers[PICTURE_CHANGES].read(PictureForm.write(noise))


def test_an_eye_on_the_dehydrated_form_takes_picture_changes_and_still_refuses_pictures(tmp_path):
    """Intention: the mark lets tags, the Eye's own actions and picture changes in - not a plain picture."""
    (tmp_path / MARK).write_text("{}", encoding="utf-8")
    heads = Heads()
    assert hold(tmp_path, heads)
    data, meta = heads.readers[PICTURE_CHANGES].read(dehydrated(_smooth()))
    assert heads.take(PICTURE_CHANGES, data, meta).modality == PICTURE_CHANGES
    with pytest.raises(ValueError):
        heads.take("picture", np.zeros((3, 4, 4), dtype=np.uint8), Metadata("picture"))
