# WARP3/warp2/equation_book/tests/test_a_lanes_shift_costs_the_same_for_any_lane_count.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/equation_book/tests/test_a_lanes_shift_costs_the_same_for_any_lane_count.py
#  Used by   : the test suite; CHECK_FIXES.bat.
#  Uses      : warp2/equation_book/rules/shift.py; numpy; (stdlib) time.
#  Description:
#    The shift's "one in k first" order is the same order as joining each
#    lane at[lane::k] (what every kept file was written with), for small and
#    far lane counts, and making it for a lane count near half the list costs
#    about what it costs for a few lanes (BUILD_LOG 2439: the old loop made a
#    slice per lane, a third of the web picture's minutes).
#  User intention (Andrew, 2026-11-14 15:59): "The only things that matter are
#    storage space and time to generate from storage."
# ============================================================================
from __future__ import annotations

import time

import numpy as np

from warp2.equation_book.rules.shift import LANES, _order


def _joined(n: int, k: int) -> np.ndarray:
    """Intention: the order as the lanes joined one by one - the order the files already kept were written with."""
    at = np.arange(n)
    return np.concatenate([at[lane::k] for lane in range(k)])


def test_the_lanes_order_is_the_lanes_joined():
    """Intention: nothing kept before reads back differently - the same order for every size and lane count."""
    for n in (16, 17, 100, 1001, 99991):
        for k in sorted({2, 3, 4, 7, 8, 1000, n // 3, n // 2 - 1, n - 1}):
            if 2 <= k < n:
                assert np.array_equal(_order(LANES, k, n), _joined(n, k)), (n, k)


def _seconds(n: int, k: int) -> float:
    """Intention: the least of three makings of this order, so one slow moment does not count."""
    best = None
    for _ in range(3):
        began = time.perf_counter()
        _order(LANES, k, n)
        took = time.perf_counter() - began
        best = took if best is None else min(best, took)
    return best


def test_far_lanes_cost_about_what_few_lanes_cost():
    """Intention: a repeat distance near half the list is not a slice per lane (the old loop took ~37x longer)."""
    n = 1_000_000
    few, far = _seconds(n, 8), _seconds(n, n // 2 - 1)
    assert far < 5 * few + 0.01, (few, far)
