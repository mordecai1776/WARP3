# WARP3/warp2/house/tests/test_the_room_is_looked_at_as_each_answer_begins.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_the_room_is_looked_at_as_each_answer_begins.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/{keeper,house}.py, warp2/room/budget.py.
#  Description:
#    The house answers one request at a time, so the look between requests
#    never comes during a long answer. As each answer begins, the other
#    models, used longest ago first, are put down until the asked model's
#    own need fits the room now; with room, nothing goes; the asked model is
#    never put down for itself.
#  User intention (Andrew, 2026-11-09 18:37): "if it doesn't have enough, it
#    needs to adjust." 19:05: models kept while there is room. (BUILD_LOG 2136.)
# ============================================================================
from __future__ import annotations

from warp2.house.keeper import Keeper
from warp2.room.budget import Budget

GB = 2 ** 30


def _keeper(free):
    """Intention: a keeper whose machine has `free["now"]` bytes and owes nothing to the rest of the machine."""
    ticks = iter(range(100))
    return Keeper(budget=Budget(free=lambda: free["now"], owed=lambda: 0, held=lambda: 0),
                  own=lambda: 0, clock=lambda: next(ticks))


def test_as_an_answer_begins_the_others_go_oldest_first_until_its_need_fits():
    """Intention: three held with room; the room goes; asking the newest puts down the oldest until 3 GB fits."""
    free = {"now": 20 * GB}
    keeper = _keeper(free)
    keeper.load("granite", 7 * GB, lambda: object())
    keeper.load("coder", 3 * GB, lambda: object())
    keeper.load("qwen3", 3 * GB, lambda: object())
    assert keeper.ready("qwen3") == []
    free["now"] = GB

    def shrink(name, row=None):
        free["now"] += 1 * GB
        return Keeper.put_down(keeper, name)
    keeper.put_down = shrink
    assert keeper.ready("qwen3") == ["granite", "coder"]
    assert list(keeper.held) == ["qwen3"]


def test_the_asked_model_is_never_put_down_for_itself_and_one_not_held_is_left_to_its_load():
    """Intention: with no room and nothing else held, the asked model stays; an unheld name puts nothing down."""
    free = {"now": 10 * GB}
    keeper = _keeper(free)
    keeper.load("only", 3 * GB, lambda: object())
    free["now"] = 0
    assert keeper.ready("only") == [] and list(keeper.held) == ["only"]
    assert keeper.ready("missing") == []


def test_the_house_looks_at_the_room_when_a_held_model_is_asked(tmp_path):
    """Intention: House.runner on a held model calls the keeper's ready for that name."""
    from warp2.house.house import House

    class Shelf:
        def find(self, name):
            return {"kind": "text", "path": str(tmp_path), "adapter": ""}

    class Seen(Keeper):
        asked = []

        def ready(self, name):
            self.asked.append(name)
            return []

    keeper = Seen(budget=Budget(free=lambda: 10 * GB, owed=lambda: 0, held=lambda: 0), own=lambda: 0)
    keeper.load("qwen3", GB, lambda: object())
    house = House(tmp_path, tmp_path, shelf=Shelf(), keeper=keeper)
    house.runner("qwen3")
    assert Seen.asked == ["qwen3"]
