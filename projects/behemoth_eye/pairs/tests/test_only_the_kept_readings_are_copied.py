# WARP3/projects/behemoth_eye/pairs/tests/test_only_the_kept_readings_are_copied.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_only_the_kept_readings_are_copied.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/pop_pair.py (PopPair.read, SET_ASIDE), pairs/fronts.py; torch.
#  Description:
#    A pair's read over many rows copies only the rows its set-aside keeps
#    (the newest SET_ASIDE), and keeps exactly what the old read kept.
#    Before, every row was copied and the deque dropped all but the last
#    256 - a million copies a pair in a big cascade cycle.
#  User intention (Andrew, 2026-10-16 standing grant): get everything in
#    working order; picture steps must not stall. BUILD_LOG 630.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch
from torch.overrides import TorchFunctionMode

EYE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EYE.parent))
sys.path.insert(0, str(EYE.parents[1]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_pair import SET_ASIDE, PopPair  # noqa: E402

WIDTH = 16
ROWS = SET_ASIDE * 8


class RowClones(TorchFunctionMode):
    """Intention: counts copies of single rows (one-dimensional clones) made while reading."""

    def __init__(self) -> None:
        super().__init__()
        self.rows = 0

    def __torch_function__(self, func, types, args=(), kwargs=None):
        if func is torch.Tensor.clone and args and getattr(args[0], "dim", lambda: 0)() == 1:
            self.rows += 1
        return func(*args, **(kwargs or {}))


def _pair() -> PopPair:
    """Intention: one small vector pair, as the Eye's concepts use."""
    torch.manual_seed(0)
    return PopPair("kept_rows", ["is", "is_not"], kind=VECTOR, width=WIDTH)


def test_only_the_newest_rows_are_copied():
    """Intention: a read of many rows makes no more row copies than the set-aside keeps."""
    pair = _pair()
    inputs = torch.randn(ROWS, WIDTH)
    with RowClones() as counted:
        pair.read(inputs)
    assert counted.rows <= SET_ASIDE


def test_what_is_kept_is_what_was_kept_before():
    """Intention: the kept readings are the last SET_ASIDE rows with the inverse network's shares, as before."""
    pair = _pair()
    earlier = torch.randn(10, WIDTH)
    pair.read(earlier)
    inputs = torch.randn(ROWS, WIDTH)
    pair.read(inputs)
    said = torch.softmax(pair.inverse.logits(inputs), dim=1)
    kept = list(pair.set_aside)
    assert len(kept) == SET_ASIDE
    for k, (got, row) in enumerate(zip(kept, range(ROWS - SET_ASIDE, ROWS))):
        assert torch.equal(got["input"], inputs[row])
        assert got["inverse"] == [float(v) for v in said[row]]


def test_a_short_read_keeps_every_row_after_the_old_ones():
    """Intention: fewer rows than the set-aside holds are all kept, after what was there."""
    pair = _pair()
    first = torch.randn(5, WIDTH)
    second = torch.randn(7, WIDTH)
    pair.read(first)
    pair.read(second)
    kept = [k["input"] for k in pair.set_aside]
    assert len(kept) == 12
    assert all(torch.equal(a, b) for a, b in zip(kept, list(first) + list(second)))


def test_a_measure_sets_nothing_aside():
    """Intention: aside False still keeps nothing."""
    pair = _pair()
    pair.read(torch.randn(ROWS, WIDTH), aside=False)
    assert len(pair.set_aside) == 0
