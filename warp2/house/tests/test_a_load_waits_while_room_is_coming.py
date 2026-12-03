# WARP3/warp2/house/tests/test_a_load_waits_while_room_is_coming.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_load_waits_while_room_is_coming.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/keeper.py (Keeper), warp2/house/house.py (chat's short_of_room).
#  Description:
#    A model whose need does not fit waits a look at a time while each look finds more room, and is loaded the
#    moment a look finds no more - never refused (BUILD_LOG 2342). Seen 2026-11-27: granite loaded with 190 MB of
#    room and one answer ran over half an hour.
#  User intention (Andrew, 2026-11-09 18:37): "if it doesn't have enough, it needs to adjust."; 2026-11-27 17:45: "Do it".
# ============================================================================
"""The house waits for room that is coming, and loads when no more comes."""
from __future__ import annotations

from warp2.house.keeper import LOOK_SECONDS, Keeper

MB = 2 ** 20


class _Room:
    """Intention: a room that says each of these many bytes in turn, then the last for ever."""

    def __init__(self, *rooms) -> None:
        self.rooms, self.looks = list(rooms), 0

    def reading(self, held: bool = True) -> dict:
        at = min(self.looks, len(self.rooms) - 1)
        self.looks += 1
        return {"new": self.rooms[at], "free": self.rooms[at], "owed": 0, "free_known": True, "free_from": "RAM"}


def _keeper(room, said):
    clock = {"now": 0.0}

    def pause(seconds):
        clock["now"] += seconds
    return Keeper(budget=room, own=lambda: 0, clock=lambda: clock["now"], say=said.append, pause=pause)


def test_it_waits_while_each_look_finds_more_room_and_loads_when_the_need_fits():
    said = []
    keeper = _keeper(_Room(100 * MB, 100 * MB, 300 * MB, 600 * MB), said)       # the first look is make_room's
    assert keeper.load("m", 500 * MB, lambda: "the model") == "the model"
    assert keeper.parts["wait_for_room_seconds"] == 2 * LOOK_SECONDS
    assert len(said) == 1 and "waited 2 s for room before loading m" in said[0] and "100 MB grew to 600 MB" in said[0]


def test_it_loads_at_once_when_a_look_finds_no_more_room_and_is_never_refused():
    said = []
    keeper = _keeper(_Room(100 * MB), said)
    assert keeper.load("m", 500 * MB, lambda: "the model") == "the model"
    assert keeper.parts["wait_for_room_seconds"] == LOOK_SECONDS and said == []


def test_a_need_that_fits_does_not_wait():
    said = []
    keeper = _keeper(_Room(900 * MB), said)
    keeper.load("m", 500 * MB, lambda: "the model")
    assert keeper.parts["wait_for_room_seconds"] == 0.0 and said == []


def test_the_keeper_says_when_the_machine_has_no_room_for_new_work():
    assert _keeper(_Room(0), []).short_of_room() and not _keeper(_Room(5 * MB), []).short_of_room()
