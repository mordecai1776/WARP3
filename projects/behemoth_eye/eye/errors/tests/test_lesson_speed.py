# WARP2/projects/behemoth_eye/eye/errors/tests/test_lesson_speed.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/tests/test_lesson_speed.py
#  Used by   : the test run.
#  Uses      : eye/errors/lens_bending.py (read_planes, _read),
#              eye/errors/picture_reading.py (PictureWide), eye/errors/origin_step.py.
#  Description:
#    The quicker reads of BUILD_LOG 1000 give exactly the numbers the slow ones
#    did: every channel read at once equals the channels read one by one; a
#    picture's whole reading is the same the second time (remembered) and the
#    same as a fresh one; and metadata still fills its own room each time.
#  User intention (Andrew, 2026-10-30): "is there anything we can do to improve
#    training ... go on and start making changes when you get anything."
# ============================================================================
"""The quicker lesson reads say exactly what the slow ones said."""
from __future__ import annotations

import numpy as np
import torch

from projects.behemoth_eye.eye.errors.lens_bending import _read, read_planes
from projects.behemoth_eye.eye.errors.picture_reading import WIDTH, PictureWide


def _slow_read(plane, rows, cols):
    """Intention: the reader as it was before 955 — one plane, rows and columns indexed separately."""
    high, wide = plane.shape
    r, c = np.clip(rows, 0.0, high - 1.0), np.clip(cols, 0.0, wide - 1.0)
    r0, c0 = np.floor(r).astype(int), np.floor(c).astype(int)
    r1, c1 = np.minimum(r0 + 1, high - 1), np.minimum(c0 + 1, wide - 1)
    fr, fc = r - r0, c - c0
    top = plane[r0, c0] * (1 - fc) + plane[r0, c1] * fc
    bottom = plane[r1, c0] * (1 - fc) + plane[r1, c1] * fc
    return top * (1 - fr) + bottom * fr


def test_every_channel_at_once_reads_exactly_what_each_channel_read_alone():
    rng = np.random.default_rng(3)
    picture = rng.random((3, 37, 53))
    rows = rng.uniform(-3.0, 40.0, size=(64, 9))   # Intention: places outside the picture too — they read the edge.
    cols = rng.uniform(-3.0, 56.0, size=(64, 9))
    together = read_planes(picture, rows, cols)
    assert together.shape == (3, 64, 9)
    for channel in range(3):
        assert np.array_equal(together[channel], _slow_read(picture[channel], rows, cols))
        assert np.array_equal(_read(picture[channel], rows, cols), _slow_read(picture[channel], rows, cols))


def test_a_picture_read_again_is_remembered_and_says_the_same_and_metadata_fills_afresh():
    rng = np.random.default_rng(5)
    picture = rng.random((3, 40, 60))
    PictureWide._remembered.clear()
    first = PictureWide().of(picture)
    assert first.shape == (WIDTH,)
    assert len(PictureWide._remembered) == 1
    again = PictureWide().of(picture)
    assert torch.equal(first, again) and len(PictureWide._remembered) == 1
    with_meta = PictureWide().of(picture, metadata=[0.5, -0.25])
    own = WIDTH - 13
    assert torch.equal(with_meta[:own], first[:own])
    assert with_meta[own].item() == 0.5 and with_meta[own + 1].item() == -0.25 and with_meta[-1].item() == 1.0
    assert first[-1].item() == 0.0
    # Intention: a different picture is a different reading, and the memory stays bounded.
    for i in range(12):
        PictureWide().of(rng.random((3, 20 + i, 30)))
    assert len(PictureWide._remembered) <= 8


def test_each_colour_has_its_own_origin_as_a_split_from_the_shared_one_and_older_kept_concepts_still_come_back():
    """Intention (BUILD_LOG 1003): the split pair exists, starts at nought (so nothing changes until it learns), is
    kept, and a concept kept without one is restored with a new one."""
    from projects.behemoth_eye.eye.errors.error_concept import ErrorConcept, SPLIT_OUTPUTS
    concept = ErrorConcept("colour fringing", "cpu")
    picture = np.random.default_rng(2).random((3, 24, 32))
    where = np.array([[3.0, 4.0], [10.0, 20.0], [20.0, 7.0]])
    each = concept.moved_by_channel(picture, where, numbers=np.zeros(len(concept.numbers)))
    assert each.shape == (3, 3, 2) and np.allclose(each, concept.moved(picture, where, numbers=np.zeros(len(concept.numbers)))[None])
    kept = concept.kept()
    assert "split" in kept and list(concept.split.classes) == SPLIT_OUTPUTS
    back = ErrorConcept.restore(kept, "cpu")
    assert list(back.split.classes) == SPLIT_OUTPUTS
    kept.pop("split")
    older = ErrorConcept.restore(kept, "cpu")
    assert list(older.split.classes) == SPLIT_OUTPUTS
    assert np.allclose(older.split_by(picture, where, numbers=np.zeros(len(older.numbers))), 0.0)
