# WARP3/warp2/room/by_itself.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/by_itself.py
#  Used by   : warp2/record/supervisor.py (`room_for` and `refused` decide
#              what room a step's child gets and whether it is refused);
#              warp2/room/tests/.
#  Uses      : warp2/work/side/turns.py (ORDER - every side step there is, each
#              saying for itself whether it sizes its own work), read once and
#              held.
#  Description:
#    WHICH STEPS SIZE THEIR OWN WORK TO THE ROOM THERE IS. A step says it of
#    itself (`Step.sizes_itself`, BUILD_LOG 2439); this answers the same
#    question from the step's NAME, which is all the supervisor has when it is
#    about to start the step's child. Read once a process and held, because the
#    answer cannot change while the code is the code.
#    WHY IT MATTERS HERE. A step that asks the room for every piece it takes on
#    can work in any room at all, so it must never be made to wait for a
#    remembered need, and must never be refused for room. Measured on the live
#    warp (2026-11-30 15:41): `find_what_needs_tags` refused for needing
#    1,067 MB, `dehydrate_what_is_not` for 3,015 MB, and `learn_from_the_mines`
#    refused TWICE while needing NOTHING AT ALL - all three size their own work.
#  User intention (Andrew, 2026-11-29 19:00): "the memory should not work like
#    that it should adapt to what is there with what it is doing." 2026-11-26
#    20:36: "it should not ever have to paws for ram." BUILD_LOG 2458.
# ============================================================================
"""Which steps size their own work to the room, asked by the step's name."""
from __future__ import annotations

# Intention: worked out once a process - the steps are classes in the code, so the answer does not change while
# the process runs. None means it has not been read yet.
_HELD: set | None = None


def _read() -> set:
    """Intention: the names of every step that says it sizes its own work. A tree whose steps cannot be read
    leaves the set empty, which is the careful answer: nothing is treated as sizing itself on a guess."""
    try:
        from warp2.work.side.turns import ORDER
        return {str(step.verb) for step in ORDER if getattr(step, "sizes_itself", False)}
    except Exception:  # fault: ok - the steps cannot be read here (a tool, a test tree); nothing claims to size itself
        return set()


def sizes_itself(verb) -> bool:
    """Intention: whether this step sizes its own work to the room, by name."""
    global _HELD
    if _HELD is None:
        _HELD = _read()
    return str(verb) in _HELD


def forget() -> None:
    """Intention: read the steps again - for a test, and for a process that has taken up changed code."""
    global _HELD
    _HELD = None


def room_for(verb, room, stop, need: int, give_back=None) -> dict:
    """The room a step's child gets before it starts: no waiting for a step that sizes its own work, the wait for
    its measured need otherwise.

    Intention (BUILD_LOG 2458): the one place that decides this, so the supervisor reads as what it does and the
    rule can be read and tested on its own. `room` is a RoomWait; `need` is what this step was measured to need.
    Intention (BUILD_LOG 2895): WHEN THE ROOM IS LESS THAN THE STEP WAS MEASURED TO NEED, THE RUNNER FIRST LETS GO
    OF WHAT IT HOLDS (`give_back`: the Eye, saved first) - adapting by making room, not by waiting. Seen live
    2026-12-11/12: learn_the_dehydrated_form (sizes itself, measured to need ~21 GB) was handed 320-599 MB while
    the runner held 21-33 GB, and its child died loading the Eye (exit 3221225477) three times in eleven hours.
    "gave_back_first" says on the step's line whether this happened.
    """
    gave = False
    if give_back is not None and int(need) > 0 and int(room.room_there_is()["room"]) < int(need):
        try:
            give_back()
            gave = True
        except Exception:  # fault: ok - giving back is an offer; the step still gets the room there is, as before
            pass
    given = room.room_there_is() if sizes_itself(verb) else room.wait_for(int(need), stop)
    given["gave_back_first"] = gave
    return given


def refused(verb, given: dict) -> bool:
    """Whether a step is refused for room.

    Intention (BUILD_LOG 2458): only a step that needs a lump of memory before it can start, and has nowhere to
    put it, is refused. A step that sizes its own work takes whatever there is and is never refused - which is
    what `learn_from_the_mines` needed (refused twice on 2026-11-30 while its own need was nought),
    `find_what_needs_tags` and `dehydrate_what_is_not`.
    A step that has never been measured is still refused when there is no room at all, as it was: its first run
    is what measures it, and that run should happen in a moment when the machine has something to give, not in
    the tightest one. Nothing here loosens the fence that keeps the warp off the page file.
    """
    return int(given.get("room", 0)) <= 0 and not sizes_itself(verb)
