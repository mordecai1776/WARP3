# WARP3/warp2/room/tests/test_a_step_that_sizes_itself_is_never_refused_for_room.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/
#              test_a_step_that_sizes_itself_is_never_refused_for_room.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/room/by_itself.py (sizes_itself, room_for, refused);
#              warp2/room/wait.py (RoomWait.room_there_is).
#  Description:
#    THE SECOND PLACE THE WARP WAITED FOR MEMORY, AND WHAT IT DOES NOW. Before
#    a step's child starts, the supervisor asked the room system for the step's
#    measured need and refused the step when nothing was free. A step that
#    sizes its own work to the room neither waits nor is refused: it is handed
#    the room there is and takes pieces that fit. Every other step is refused
#    as before, because its first run is what measures it and the fence that
#    keeps the warp off the page file is not loosened here.
#  User intention (Andrew, 2026-11-29 19:00): "the memory should not work like
#    that it should adapt to what is there with what it is doing." Measured on
#    the live warp (2026-11-30 15:41-15:42): find_what_needs_tags refused for
#    1,067 MB, dehydrate_what_is_not for 3,015 MB, learn_from_the_mines refused
#    twice while needing nothing. BUILD_LOG 2458.
# ============================================================================
"""A step that sizes its own work takes the room there is; nothing that needs nothing is refused."""
from warp2.room import by_itself
from warp2.room.wait import RoomWait

MB = 2 ** 20


class _Budget:
    """Intention: stands in for the room system, with a fixed look at the machine."""

    def __init__(self, new: int) -> None:
        """Intention: how much a new piece of work may take, in bytes (it may be nought or less)."""
        self.new, self.looks = new, 0

    def reading(self, held: bool = True) -> dict:
        """Intention: one look, counted so a test can show nothing waited."""
        self.looks += 1
        return {"free": max(0, self.new), "owed": 0, "held": 0, "new": self.new, "free_known": True,
                "free_from": "a test"}


class _NeverWaits(RoomWait):
    """Intention: a room wait whose waiting would be a failure - it says so if it is ever asked to."""

    def wait_for(self, need, stop):
        """Intention: being asked to wait at all is the thing under test."""
        raise AssertionError("a step that sizes its own work must not be made to wait for room")


def test_the_steps_that_size_their_own_work_are_known_by_name():
    by_itself.forget()
    assert by_itself.sizes_itself("dehydrate_what_is_not") is True
    assert by_itself.sizes_itself("find_what_needs_tags") is True
    assert by_itself.sizes_itself("learn_from_the_mines") is True
    assert by_itself.sizes_itself("train_pairs") is False
    assert by_itself.sizes_itself("a step that is not in the warp") is False


def test_the_room_there_is_comes_back_with_no_waiting(monkeypatch):
    # Intention: one look at the machine, nothing slept, and the room is what a new piece of work may take.
    budget = _Budget(900 * MB)
    said = RoomWait(budget=budget, sleep=lambda seconds: (_ for _ in ()).throw(AssertionError("slept"))).room_there_is()
    assert said["room"] == 900 * MB and said["waited"] == 0.0 and said["fits"] is True
    assert said["need"] == 0 and said["halted"] is False and budget.looks == 1
    assert said["reading"]["new"] == 900 * MB
    # a machine with nothing to give is still answered, with nothing - the step then crawls, which is work
    assert RoomWait(budget=_Budget(-50 * MB)).room_there_is()["room"] == 0


def test_a_step_that_sizes_itself_is_handed_the_room_and_never_waits():
    by_itself.forget()
    room = _NeverWaits(budget=_Budget(120 * MB))
    given = by_itself.room_for("dehydrate_what_is_not", room, None, 3015 * MB)
    assert given["room"] == 120 * MB and given["waited"] == 0.0
    assert by_itself.refused("dehydrate_what_is_not", given) is False
    # and with nothing free at all it is still not refused
    nothing = by_itself.room_for("find_what_needs_tags", _NeverWaits(budget=_Budget(0)), None, 1067 * MB)
    assert nothing["room"] == 0 and by_itself.refused("find_what_needs_tags", nothing) is False


def test_a_step_that_sizes_itself_is_not_refused_whatever_its_need_says():
    # Intention: this is what the live warp did twice on 2026-11-30 - learn_from_the_mines, whose own need is
    # nothing, refused for room. It sizes its own work, so there was nothing to refuse it for.
    by_itself.forget()
    assert by_itself.refused("learn_from_the_mines", {"room": 0, "need": 0}) is False
    assert by_itself.refused("dehydrate_what_is_not", {"room": 0, "need": 3015 * MB}) is False
    # a step that is not one of those is refused as before - its first run is what measures it, and that run
    # belongs in a moment when the machine has something to give
    assert by_itself.refused("train_pairs", {"room": 0, "need": 0}) is True


def test_a_step_that_needs_a_lump_still_waits_and_is_still_refused():
    # Intention: nothing here loosens the fence. A step that must have a lump of memory before it can start still
    # waits for it, and is still refused when the machine has nowhere to put it - that is what keeps the warp off
    # the page file.
    by_itself.forget()
    budget = _Budget(0)
    slept = []
    room = RoomWait(budget=budget, sleep=slept.append, every=0.0)
    given = by_itself.room_for("train_pairs", room, None, 8994 * MB)
    assert given["fits"] is False and given["room"] == 0
    assert by_itself.refused("train_pairs", given) is True
