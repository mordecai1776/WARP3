# WARP3/warp2/room/tests/test_the_room_fits_the_work_instead_of_waiting_for_it.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/
#              test_the_room_fits_the_work_instead_of_waiting_for_it.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/room/tight.py (room_now, tight); warp2/work/side/turns.py
#              (SideTurns._fits_the_room); warp2/work/side/step.py (Step).
#  Description:
#    THE ROOM IS A READING, NOT A GATE. How much room there is is read at the
#    moment it is asked for, and a machine that cannot say is never called
#    tight. When the room IS tight the turn goes to the steps that size their
#    own work to it, and when nothing sizes itself every step is still in the
#    running - the warp is never left with nothing to do because memory is
#    short.
#  User intention (Andrew, 2026-11-29 19:00): "why does it say it was pawsed
#    for memory the memory should not work like that it should adapt to what is
#    there with what it is doing." BUILD_LOG 2439.
# ============================================================================
"""The room read at the moment, and the work narrowed to it instead of waiting for it."""
from warp2.room import tight as room
from warp2.work.side.step import Step
from warp2.work.side.turns import SideTurns

MB = 2 ** 20


class _Step(Step):
    """Intention: a step with a name, which may or may not size its own work."""

    def __init__(self, verb: str, sizes: bool) -> None:
        """Intention: nothing shared - these are only ever asked their name and whether they size themselves."""
        self.verb, self.sizes_itself = verb, sizes


def _machine(monkeypatch, free, floor) -> None:
    """Intention: a machine with this much free and this much room kept for the rest of it."""
    from warp2.work import memory_gate
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: free)
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: None)
    monkeypatch.setattr(memory_gate, "floor_bytes", lambda: floor)


def test_the_room_is_read_at_the_moment_and_says_how_much_is_short(monkeypatch):
    _machine(monkeypatch, 900 * MB, 2000 * MB)
    said = room.room_now()
    assert said["tight"] is True and said["short_by"] == 1100 * MB and said["free"] == 900 * MB
    assert room.tight() is True
    _machine(monkeypatch, 4000 * MB, 2000 * MB)
    assert room.room_now()["tight"] is False and room.room_now()["short_by"] == 0
    assert room.tight() is False


def test_a_machine_that_cannot_say_is_never_called_tight(monkeypatch):
    # Intention: the warp does not narrow its work on a guess.
    _machine(monkeypatch, None, 2000 * MB)
    assert room.room_now() == {"free": None, "floor": 2000 * MB, "short_by": 0, "tight": False, "known": False}
    assert room.tight() is False
    # nor when the floor is off
    _machine(monkeypatch, 10 * MB, 0)
    assert room.room_now()["tight"] is False


def test_a_tight_room_gives_the_turn_to_the_steps_that_size_themselves(monkeypatch):
    # Intention (Andrew, 2026-11-29 19:00): the work adapts to what is there. The steps that ask the room for
    # every piece they take on can run in any room, so when the room is short they are the ones given turns.
    mine = [_Step("a_big_one", False), _Step("dehydrate_what_is_not", True), _Step("another_big_one", False)]
    monkeypatch.setattr(room, "tight", lambda: True)
    monkeypatch.setattr(SideTurns, "__init__", lambda self, *a, **k: None)
    turns = SideTurns()
    assert [step.verb for step in turns._fits_the_room(mine)] == ["dehydrate_what_is_not"]
    # with room, every step is back in the running, in its own order
    monkeypatch.setattr(room, "tight", lambda: False)
    assert [step.verb for step in turns._fits_the_room(mine)] == [step.verb for step in mine]


def test_when_nothing_sizes_itself_every_step_is_still_in_the_running(monkeypatch):
    # Intention: a short room must never leave the warp with nothing to do; it is a choice between steps, not a
    # reason to stop having any.
    mine = [_Step("a_big_one", False), _Step("another_big_one", False)]
    monkeypatch.setattr(room, "tight", lambda: True)
    monkeypatch.setattr(SideTurns, "__init__", lambda self, *a, **k: None)
    turns = SideTurns()
    assert [step.verb for step in turns._fits_the_room(mine)] == [step.verb for step in mine]


def test_a_room_that_cannot_be_read_leaves_every_step_in_the_running(monkeypatch):
    def breaks():
        raise OSError("the machine could not be read")
    mine = [_Step("a_big_one", False), _Step("dehydrate_what_is_not", True)]
    monkeypatch.setattr(room, "tight", breaks)
    monkeypatch.setattr(SideTurns, "__init__", lambda self, *a, **k: None)
    turns = SideTurns()
    assert [step.verb for step in turns._fits_the_room(mine)] == [step.verb for step in mine]


def test_a_step_says_for_itself_whether_it_sizes_its_own_work():
    # Intention: the default is that a step does not size itself - a step says so only when its body really asks
    # the room for every piece it takes on.
    assert Step.sizes_itself is False
    from warp2.work.side.dehydrate_rest import DehydrateRestStep
    from warp2.work.side.mine_lessons import MineLessonsStep
    from warp2.work.side.needs_tags import NeedsTagsStep
    assert (DehydrateRestStep.sizes_itself, NeedsTagsStep.sizes_itself, MineLessonsStep.sizes_itself) == \
           (True, True, True)
