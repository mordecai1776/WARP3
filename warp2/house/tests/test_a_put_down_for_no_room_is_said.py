# WARP3/warp2/house/tests/test_a_put_down_for_no_room_is_said.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_put_down_for_no_room_is_said.py
#  Used by   : pytest.
#  Uses      : warp2/house/keeper.py, warp2/room/budget.py.
#  Description:
#    When the house puts a model down because the machine has no room for new
#    work, it says so, and says whether the free room was read at all. An
#    unread free counts as nought room, so before this a model could go for a
#    room nobody saw, and nothing anywhere recorded it (Grok 808).
#  User intention (Andrew, 2026-09-18): "when fixing loose ends, build the
#    prevention into the system so they cannot recur". (BUILD_LOG 2294.)
# ============================================================================
from __future__ import annotations

from warp2.house.keeper import Keeper
from warp2.room.budget import Budget

GB = 2 ** 30


def _keeper(free, said):
    """Intention: a keeper whose free reading is `free()` and whose lines go to `said`."""
    ticks = iter(range(100))
    return Keeper(budget=Budget(free=free, owed=lambda: 2 * GB, held=lambda: 0),
                  own=lambda: 0, clock=lambda: next(ticks), say=said.append)


def test_a_put_down_on_an_unread_free_says_the_free_was_not_read():
    """Intention: neither RAM nor commit could be read - the model still goes (fail closed), and the line says why."""
    said = []
    keeper = _keeper(lambda: (None, None), said)
    keeper.load("first", GB, lambda: object())
    assert keeper.give_back() == ["first"]
    assert len(said) == 1 and "first" in said[0] and "NOT READ" in said[0]


def test_a_put_down_on_a_read_free_says_how_much_was_free():
    """Intention: a real lack of room names the free, where it was read and what was owed."""
    said = []
    keeper = _keeper(lambda: (GB, "RAM"), said)
    keeper.load("first", GB, lambda: object())
    assert keeper.give_back() == ["first"]
    assert len(said) == 1 and "free 1024 MB from RAM" in said[0] and "owed 2048 MB" in said[0]


def test_nothing_is_said_when_nothing_is_put_down():
    """Intention: with room, no model goes and no line is written."""
    said = []
    keeper = _keeper(lambda: (8 * GB, "RAM"), said)
    keeper.load("first", GB, lambda: object())
    assert keeper.give_back() == [] and said == []


class _Breaks:
    """Intention: a held model whose close fails, as a put-down that ends part way."""

    def close(self):
        raise RuntimeError("closing failed")


def test_the_reading_is_said_before_the_model_is_put_down():
    """Intention (BUILD_LOG 2309; Grok 810): a put-down that fails part way still leaves the reading it was made on."""
    said = []
    keeper = _keeper(lambda: (GB, "RAM"), said)
    keeper.load("first", GB, lambda: _Breaks())
    try:
        keeper.give_back()
    except RuntimeError:
        pass
    assert len(said) == 1 and "first" in said[0] and "free 1024 MB from RAM" in said[0]
