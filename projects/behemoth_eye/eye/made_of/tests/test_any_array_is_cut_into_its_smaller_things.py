# WARP3/projects/behemoth_eye/eye/made_of/tests/test_any_array_is_cut_into_its_smaller_things.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_any_array_is_cut_into_its_smaller_things.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/made_of/cut.py, eye/heads/shapes.py; numpy.
#  Description:
#    Every one of the seven shapes is cut the same way: each level is the whole input exactly (put back
#    together it is the array that was cut, no point lost or held twice); the smallest pieces are at least one
#    glimpse along every axis and cannot be cut again; a longer input has more levels and nothing else changes;
#    an axis already too short for two glimpses is left whole while the others are cut; odd lengths lose
#    nothing; bottom-up gives the smallest first and the whole last, each piece once; a piece is a view, not a
#    copy; and data that is not the shape's is refused.
#  User intention (Andrew, 2026-12-03 16:30): "get that system set up for every modality".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from projects.behemoth_eye.eye.made_of import cut  # noqa: E402


def _data(shape: Shape, glimpses: int, channels: int = 2) -> np.ndarray:
    """Intention: data of a shape, each axis `glimpses` glimpses long and one point more (so lengths are odd)."""
    size = (channels,) + tuple(glimpse * glimpses + 1 for glimpse in shape.retina)
    return np.arange(int(np.prod(size)), dtype=np.int64).reshape(size)


@pytest.mark.parametrize("shape", Shape.all(), ids=lambda shape: shape.name())
def test_every_level_of_every_shape_is_the_whole_exactly(shape):
    data = _data(shape, glimpses=5)
    made = cut.levels(data, shape)
    assert len(made) > 1 and np.shares_memory(made[0][0].data, data)
    for level in made:
        assert np.array_equal(cut.put_back(level, data), data)
    for piece in made[-1]:
        assert cut.halves(piece, shape) == []
        assert all(stop - start >= glimpse for (start, stop), glimpse in zip(piece.where, shape.retina))
        assert all(stop - start < glimpse + glimpse for (start, stop), glimpse in zip(piece.where, shape.retina))


def test_a_longer_sound_has_more_levels_and_nothing_else_changes():
    sound = Shape(0, True)
    glimpse = sound.retina[0]
    short, long = np.zeros((1, glimpse * 4)), np.zeros((1, glimpse * 64))
    assert len(cut.levels(short, sound)) == 3 and len(cut.levels(long, sound)) == 7
    assert {piece.data.shape[1] for piece in cut.levels(long, sound)[-1]} == {glimpse}
    assert len(cut.levels(np.zeros((1, glimpse)), sound)) == 1, "one glimpse long: one thing"
    assert len(cut.levels(np.zeros((1, glimpse + glimpse - 1)), sound)) == 1, "under two glimpses: one thing"


def test_an_axis_too_short_to_cut_is_left_whole_while_the_others_are_cut():
    video = Shape(2, True)
    high, wide, long = video.retina
    data = np.zeros((3, high * 4, wide * 4, long))
    last = cut.levels(data, video)[-1]
    assert {piece.data.shape for piece in last} == {(3, high, wide, long)}
    assert len(last) == 16


def test_bottom_up_gives_the_smallest_first_the_whole_last_and_each_piece_once():
    sound = Shape(0, True)
    data = np.arange(sound.retina[0] * 6).reshape(1, -1)
    order = cut.smallest_first(data, sound)
    assert order[-1].level == 0 and order[-1].where == ((0, data.shape[1]),)
    assert [piece.level for piece in order] == sorted((piece.level for piece in order), reverse=True)
    assert len({piece.where for piece in order}) == len(order)
    assert order[0].name().startswith("level 2 at 0:")


def test_a_piece_is_a_view_and_data_of_another_shape_is_refused():
    picture = Shape(2, False)
    data = _data(picture, glimpses=3)
    piece = cut.levels(data, picture)[-1][0]
    assert np.shares_memory(piece.data, data)
    with pytest.raises(ValueError):
        cut.whole(np.zeros((2, 5)), picture)
    with pytest.raises(ValueError):
        cut.put_back(cut.levels(data, picture)[-1][1:], data)
