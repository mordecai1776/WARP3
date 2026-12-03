# WARP3/warp2/house/tests/test_the_house_keeps_a_model_whose_put_down_cannot_help.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_the_house_keeps_a_model_whose_put_down_cannot_help.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/keeper.py, warp2/room/budget.py.
#  Description:
#    Seen 2026-11-25 (state/house/residency): before each granite answer the
#    keeper put the coder model down to fit granite's 6 GB need, though the
#    coder held 0.03-0.34 GB and putting it down could never make 6 GB fit;
#    the coder's next ask then waited ~50 s to load again instead of ~5 s.
#    A put-down that cannot close the gap is not made; one that can still is.
#  User intention (Andrew, 2026-11-09 19:05): "holds models like ollama ...
#    inside the warp" - kept while there is room. 18:37: "if it doesn't have
#    enough, it needs to adjust." (BUILD_LOG 1484, 1487, 2136, 2246.)
# ============================================================================
from __future__ import annotations

from warp2.house.keeper import Keeper
from warp2.room.budget import Budget

GB = 2 ** 30
MB = 2 ** 20


def _keeper(free):
    """Intention: a keeper whose machine has `free["now"]` bytes, owes nothing, and whose loads cost nothing measured."""
    ticks = iter(range(100))
    return Keeper(budget=Budget(free=lambda: free["now"], owed=lambda: 0, held=lambda: 0),
                  own=lambda: 0, clock=lambda: next(ticks))


def _hold(keeper, name, held_bytes, need):
    """Intention: a model held as the house holds one loaded from its small form - small measured, large need."""
    keeper.held[name] = {"thing": object(), "bytes": held_bytes, "need": need, "used": keeper.clock()}


def test_a_small_model_is_not_put_down_for_a_need_it_cannot_make_fit():
    """Intention: 1 GB free, granite needs 6 GB; the coder holds 0.3 GB - it stays held, granite answers anyway."""
    free = {"now": 1 * GB}
    keeper = _keeper(free)
    _hold(keeper, "coder", 300 * MB, 3 * GB)
    _hold(keeper, "granite", 80 * MB, 6 * GB)
    assert keeper.ready("granite") == []
    assert sorted(keeper.held) == ["coder", "granite"]


def test_a_put_down_that_closes_the_gap_is_still_made():
    """Intention: 1 GB free, need 3 GB, the older model holds 4 GB - it is put down and the need fits."""
    free = {"now": 1 * GB}
    keeper = _keeper(free)
    _hold(keeper, "big", 4 * GB, 4 * GB)
    _hold(keeper, "asked", 1 * GB, 3 * GB)

    def gives_back(name):
        free["now"] += keeper.held[name]["bytes"]
        return Keeper.put_down(keeper, name)
    keeper.put_down = gives_back
    assert keeper.ready("asked") == ["big"]
    assert list(keeper.held) == ["asked"]


def test_with_room_nothing_goes():
    """Intention: the need already fits; nothing is put down."""
    keeper = _keeper({"now": 10 * GB})
    _hold(keeper, "coder", 300 * MB, 3 * GB)
    _hold(keeper, "granite", 80 * MB, 6 * GB)
    assert keeper.ready("granite") == [] and len(keeper.held) == 2
