# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_allocate.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_allocate.py
#  Used by   : the test suite.
#  Uses      : spot/allocate.py.
#  Description:
#    THE THREE PROMISES THE ALLOCATOR MAKES, each guarded.
#
#      CONSERVED  a pass spends exactly the budget a uniform pass would have.
#                 "Adaptive" must not quietly become "more expensive" — the run
#                 has to cost what it was projected to cost, and the projection
#                 printed after pass 1 depends on this being exact.
#      NO CUTOFF  every cell keeps a floor of its even share forever. A cell
#                 retired at 10^3 for looking flat could never show that it was
#                 about to move at 10^4, which is the depth this experiment is
#                 about — the cut would be self-confirming.
#      CONTINUOUS a small change in the evidence makes a small change in the
#                 budget. No bins, no ranks, no "top k".
#  User intention (Andrew 2026-07-26):
#    "lets make the grid self adaptive per step with the same ammount."
# ============================================================================
from __future__ import annotations

from spot import allocate


def _row(sd=None, lp=None):
    """A report row as the allocator sees it.

    `sd` is now finds EXCESS, not sigma: the allocator was moved off sigma
    after a three-init variance estimate collapsed to 0.054 and handed one node
    count twice the depth it had earned. `lp` is the false-alarm RATIO, where
    higher means more leakage onto unseen figures.
    """
    return {"mem_finds_image_excess": sd, "test_false_alarm_ratio": lp}


def test_the_budget_is_conserved_exactly():
    cells = [f"c{i}" for i in range(80)]
    cur = {c: _row(sd=i * 0.01) for i, c in enumerate(cells)}
    prev = {c: _row(sd=0.0) for c in cells}
    for total in (1, 7, 100, 4_213, 1_000_000):
        share, _w = allocate.plan(cells, cur, prev, total)
        assert sum(share.values()) == total, (total, sum(share.values()))


def test_no_cell_is_ever_cut_to_nothing():
    """One cell blazing, the rest flat — the quiet ones must still advance."""
    cells = [f"c{i}" for i in range(20)]
    cur = {c: _row(sd=0.0) for c in cells}
    cur["c7"] = _row(sd=0.9, lp=0.0)
    prev = {c: _row(sd=0.0) for c in cells}
    share, w = allocate.plan(cells, cur, prev, 20_000)
    even = 20_000 / 20
    for c in cells:
        assert share[c] > 0, f"{c} was cut to zero"
        if c != "c7":
            # the floor is a share of the EVEN split, so the quietest cell still
            # advances at a quarter of the pace rather than stopping
            assert share[c] >= 0.2 * even, (c, share[c], even)
    assert share["c7"] > even, "the moving cell did not attract extra budget"


def test_a_first_pass_with_no_evidence_is_even():
    """Before anything has been measured there is nothing to prefer, and an
    allocator that invents a preference out of floating-point dust would bias
    the whole run from its first pass."""
    cells = [f"c{i}" for i in range(10)]
    share, w = allocate.plan(cells, {}, {}, 10_000)
    assert set(share.values()) == {1000}
    assert all(abs(v - 1.0) < 1e-9 for v in w.values())


def test_movement_counts_not_only_level():
    """A cell that has just started moving must attract at least as much as one
    sitting at the same value and static. Level alone would pour the budget
    into whichever cell got lucky first and leave it there."""
    cells = ["static", "moving"]
    cur = {"static": _row(sd=0.5), "moving": _row(sd=0.5)}
    prev = {"static": _row(sd=0.5), "moving": _row(sd=0.0)}
    share, _w = allocate.plan(cells, cur, prev, 10_000)
    assert share["moving"] > share["static"]


def test_the_split_is_continuous():
    """Neighbouring evidence gets neighbouring budget — no cliff anywhere."""
    cells = ["a", "b"]
    prev = {"a": _row(sd=0.0), "b": _row(sd=0.0)}
    last = None
    for sd in [x / 200.0 for x in range(0, 81)]:     # 0.00 .. 0.40 excess
        cur = {"a": _row(sd=sd), "b": _row(sd=0.20)}
        share, _w = allocate.plan(cells, cur, prev, 100_000)
        v = share["a"]
        if last is not None:
            assert abs(v - last) < 0.05 * 100_000, f"cliff at sd={sd}"
        last = v


def test_a_negative_sigma_does_not_attract_budget():
    """Scoring BELOW an untrained net is evidence of nothing, not evidence of
    something interesting; letting a large negative pull budget would reward
    noise."""
    cells = ["below", "flat"]
    cur = {"below": _row(sd=-0.9), "flat": _row(sd=0.0)}
    prev = {"below": _row(sd=0.0), "flat": _row(sd=0.0)}
    share, _w = allocate.plan(cells, cur, prev, 10_000)
    assert share["below"] <= share["flat"]
