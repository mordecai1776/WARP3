# WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_picture_look_is_read_two_ways.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_picture_look_is_read_two_ways.py
#  Used by   : CHECK_FIXES.bat; the Eye's tests.
#  Uses      : eye/adapters.py, eye/concept_cycle.py, ladder/glimpse.py, ladder/scale.py, ladder/two_reads.py, eye/space_pair.py; numpy.
#  Description:
#    Intention (BUILD_LOG 1373): a picture look's row carries both reads - the
#    flower and the square of the same place - and its adapter is made the width
#    of both; other looks are read once, as before; an adapter kept at the old
#    width is retired, not read with the wrong width. Fails on the old code
#    (no two_reads module; the adapter's width is one glimpse).
#  User intention (Andrew, 2026-11-08 08:05; BUILD_LOG 1373): a picture look is read two ways and each read is taught on its own.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.concept_cycle import first_looks, line_of, lines_of, sides_of  # noqa: E402
from behemoth_eye.eye.ladder.glimpse import glimpse, glimpse_width, place, place_width  # noqa: E402
from behemoth_eye.eye.ladder.scale import scale_part, scale_width  # noqa: E402
from behemoth_eye.eye.ladder.two_reads import reads_width, two_ways  # noqa: E402
from behemoth_eye.eye.space_pair import SpacePair  # noqa: E402


def _picture_sides():
    eye = Eye(slots=4, device="cpu")
    rng = np.random.default_rng(3)
    taken = eye.heads.take("picture", rng.integers(0, 255, (3, 24, 20), dtype=np.uint8), Metadata("picture"))
    return eye, sides_of(taken)


def test_a_picture_look_carries_the_flower_and_the_square_of_the_same_place():
    eye, sides = _picture_sides()
    side = sides["data"]
    look = first_looks({"data": side})[0]
    row = line_of(side, look)
    w = glimpse_width(side.shape)
    assert two_ways(side.modality, side.shape)
    assert len(row) == 2 * w + place_width(side.shape) + scale_width(side.shape)
    flower = glimpse(side.levels, side.ladder.rung, look, side.shape, flower=True)
    square = glimpse(side.levels, side.ladder.rung, look, side.shape, flower=False)
    assert np.array_equal(row[:w], flower)
    assert np.array_equal(row[w:2 * w], square)
    assert not np.array_equal(flower[:-1], square[:-1])  # two reads, not one twice
    # Changed by BUILD_LOG 2826: the place, then the scale part (ladder/scale.py).
    assert np.array_equal(row[2 * w:], np.concatenate([place(look, side.shape, side.size, side.channels),
                                                        scale_part(side, look.channel)]))
    assert np.array_equal(lines_of(side, [look])[0], row)


def test_a_non_picture_look_is_read_once_as_before():
    eye, sides = _picture_sides()
    side = sides["metadata"]
    look = first_looks({"metadata": side})[0]
    row = line_of(side, look)
    assert not two_ways(side.modality, side.shape)
    assert len(row) == glimpse_width(side.shape) + place_width(side.shape) + scale_width(side.shape)
    assert reads_width(side.shape, side.modality) == glimpse_width(side.shape)


def test_the_picture_side_has_an_adapter_for_each_read_and_an_old_one_is_retired():
    # Changed by BUILD_LOG 1374 (Andrew 08:05, "each read answers on its own"): the picture side has two adapters,
    # the flower's and the square's, each the width of one read and the place; the one-adapter pair is retired.
    eye, sides = _picture_sides()
    side = sides["data"]
    key = f"{side.modality}:{side.kind}"
    old = SpacePair(f"adapter:{key}", 2 * glimpse_width(side.shape) + place_width(side.shape), "cpu")
    eye.adapters.pairs[key] = old
    pairs = eye.adapters.pairs_for(side.modality, side.kind, side.shape)
    assert [p.width for p in pairs] == [glimpse_width(side.shape) + place_width(side.shape) + scale_width(side.shape)] * 2
    assert eye.adapters.retired[key] is old and key not in eye.adapters.pairs
    look = first_looks({"data": side})[0]
    read = eye.adapters.read(side.modality, side.kind, side.shape, [line_of(side, look)])
    assert read.shape[0] == 1 and np.isfinite(read.detach().numpy()).all()
