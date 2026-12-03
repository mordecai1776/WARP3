# WARP3/projects/behemoth_eye/eye/ladder/tests/test_ladder.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/tests/test_ladder.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/ladder, eye/heads/shapes.py; numpy.
#  Description:
#    The ladder's promise, checked by running it: every value of every type
#    comes back exactly from its rungs alone, however long; each value is as
#    deep as its own precision and no deeper; levels come until the data is
#    one point; looks reach every smaller part, between points and past the
#    ends, and end where the data ends; glimpses move smoothly.
#  User intention (Andrew, 2026-09-19):
#    "we need much more complex solutions for that that work a higher level
#    of the data" — clean, adaptive, smooth.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from behemoth_eye.eye.ladder import (Levels, ValueLadder, children, first_look,  # noqa: E402
                                     glimpse, glimpse_width, is_hidden_place,
                                     is_single_place, place, place_width)
from behemoth_eye.eye.ladder.looks import Look  # noqa: E402

RNG = np.random.default_rng(0)

KINDS = {
    "uint8": RNG.integers(0, 256, (3, 17, 9), dtype=np.uint8),
    "int16": RNG.integers(-2**15, 2**15 - 1, (2, 31), dtype=np.int16),
    "int32": RNG.integers(-2**31, 2**31 - 1, (2, 50), dtype=np.int32),
    "int64 full range": RNG.integers(-2**63, 2**63 - 1, (1, 20), dtype=np.int64),
    "int64 edges": np.array([[0, 1, -1, 2**62, -2**63, 2**63 - 1]], dtype=np.int64),
    "uint64 top": np.array([[0, 2**64 - 1, 12345]], dtype=np.uint64),
    "float16": RNG.standard_normal((1, 40)).astype(np.float16),
    "float32": RNG.standard_normal((2, 33)).astype(np.float32),
    "float64 wide range": RNG.standard_normal((1, 40)) * 10.0 ** RNG.integers(-300, 300, (1, 40)),
    "float64 specials": np.array([[0.0, -0.0, np.inf, -np.inf, np.nan, 5e-324, 1.7e308]]),
    "whole numbers of any length": np.array([[2**200, -3, 7, -(2**90) + 1]], dtype=object),
    "bool": np.array([[True, False, True]]),
}


@pytest.mark.parametrize("name", list(KINDS))
def test_every_value_comes_back_exactly_from_its_rungs(name):
    data = KINDS[name]
    ladder = ValueLadder(data)
    back = ladder.rebuild()
    if data.dtype.kind == "f":
        assert back.dtype == data.dtype
        assert np.array_equal(back, data, equal_nan=True)
        assert np.array_equal(np.signbit(back), np.signbit(data))
    else:
        assert [int(v) for v in back.reshape(-1)] == [int(v) for v in data.reshape(-1)]


@pytest.mark.parametrize("name", list(KINDS))
def test_every_rung_the_network_reads_is_inside_minus_one_to_one(name):
    ladder = ValueLadder(KINDS[name])
    assert np.all(np.abs(ladder.rung(0)) <= 0.5)
    for k in range(1, int(ladder.depth.max()) + 1):
        assert np.all(np.abs(ladder.rung(k)) <= 1.0)


def test_a_value_is_as_deep_as_its_own_precision_and_no_deeper():
    ladder = ValueLadder(np.array([[256.0, 1.0, 1.0 + 2.0**-40, 0.0]]))
    depth = [int(d) for d in ladder.depth[0]]
    assert depth[3] == 0
    assert depth[0] <= depth[1] < depth[2]
    assert ladder.most_rungs(0) == depth[2]


def test_levels_keep_coming_until_the_data_is_one_point():
    coarse = ValueLadder(RNG.integers(0, 256, (2, 37, 5, 3), dtype=np.uint8)).coarse()
    levels = Levels(coarse)
    assert levels.arrays[-1].shape == (2, 1, 1, 1)
    assert len(levels) == 7
    assert levels.steps[-1] == (64.0, 8.0, 4.0)


@pytest.mark.parametrize("shape", Shape.all(), ids=lambda s: s.name())
def test_looks_cover_every_shape_and_end_where_the_data_ends(shape):
    size = {0: (), 1: (11,), 2: (7, 5), 3: (5, 3, 4)}[shape.space] + ((6,) if shape.timed else ())
    data = RNG.integers(0, 256, (1,) + size, dtype=np.uint8)
    ladder = ValueLadder(data)
    levels = Levels(ladder.coarse())
    look = first_look("data", 0, size, shape)
    seen = glimpse(levels, ladder.rung, look, shape)
    assert seen.shape == (glimpse_width(shape),)
    assert place(look, shape, size, 1).shape == (place_width(shape),)
    frontier, singles, hidden, deepest = [look], 0, 0, 0
    for _ in range(200):
        if not frontier:
            break
        nxt = []
        for current in frontier:
            singles += is_single_place(current, shape)
            hidden += is_hidden_place(current, shape, size)
            deepest = max(deepest, current.rung)
            nxt.extend(children(current, shape, ladder.most_rungs(0)))
        frontier = nxt
    assert not frontier, "the looking must end where the data ends"
    assert singles > 0 and hidden > 0
    assert deepest == ladder.most_rungs(0)


def test_the_place_before_the_first_point_is_a_hidden_place():
    shape = Shape(1, False)
    before = Look("data", 0, (-0.5,), (1.0 / 64,), 0)
    on = Look("data", 0, (3.0,), (1.0 / 64,), 0)
    between = Look("data", 0, (3.5,), (1.0 / 64,), 0)
    assert is_hidden_place(before, shape, (10,))
    assert is_hidden_place(between, shape, (10,))
    assert not is_hidden_place(on, shape, (10,))


def test_moving_closer_changes_what_is_seen_smoothly():
    shape = Shape(2, False)
    data = RNG.integers(0, 256, (1, 64, 64), dtype=np.uint8)
    ladder = ValueLadder(data)
    levels = Levels(ladder.coarse())
    steps = np.linspace(8.0, 2.0, 25)
    seen = [glimpse(levels, ladder.rung, Look("data", 0, (31.5, 31.5), (s, s), 0), shape)
            for s in steps]
    jumps = [float(np.abs(b - a).max()) for a, b in zip(seen, seen[1:])]
    assert max(jumps) < 0.1
