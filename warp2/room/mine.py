# WARP3/warp2/room/mine.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/mine.py
#  Used by   : warp2/room/inline.py (the room left after a step run inside
#              the runner); warp2/record/supervisor.py and
#              projects/behemoth_eye/eye/keeping.py read ROOM_ENV; any step
#              that sizes its own work (how many pairs, how big a batch, how
#              many layers at a time).
#  Uses      : warp2/room/budget.py.
#  Description:
#    THE ROOM THIS PROCESS WAS GIVEN. A step's child is handed the room it
#    runs fenced to (in WARP3_ROOM_BYTES, set as it starts), so the work
#    inside can size itself to it: more room, bigger pieces; less room,
#    smaller ones. Outside a child (the runner, a test) it is what a new
#    piece of work may take now, measured when asked.
#    (BUILD_LOG 2301) A child's room is read again each time it is asked for: what the child holds now and what a
#    new piece of work may take now - not the number of its first second.
#  User intention (Andrew, 2026-11-09 18:37): "it needs to be able to be
#    adaptive ... it needs to do checks, and if it doesn't have enough, it
#    needs to adjust. If it has more, it needs to adjust to that ... adaptive
#    all the way down to the hardware." (BUILD_LOG 1482.)
# ============================================================================
"""The room this process was given, so the work in it can size itself."""
from __future__ import annotations

import os

# Intention: where a child finds the room it was given.
ROOM_ENV = "WARP3_ROOM_BYTES"


def _held_by_me():
    """Intention: the memory that is this process's alone now, in bytes; None when it cannot be read."""
    try:
        import psutil
        info = psutil.Process(os.getpid()).memory_info()
        return int(getattr(info, "private", None) or info.rss)
    except Exception:  # fault: ok - a process that cannot read itself sizes its work by the room it was handed
        return None


def my_room(budget=None, held=None) -> int:
    """Intention: the bytes this process may use NOW. In a child that was handed a room: what it holds now and
    what a new piece of work may take now - the same sum its fence is moved to as it runs (room/moving.py) - so
    work that asks again sizes itself to the machine as it is at that moment, smaller when the machine got tight,
    larger when room came free (BUILD_LOG 2301; Andrew 2026-11-26 21:36: "adaptive moment to moment"; before, the
    number handed over in the child's first second was given for as long as it ran). When the process cannot
    read itself: the room it was handed. Outside a child: what a new piece of work may take now."""
    from warp2.room.budget import Budget
    new = int((budget or Budget()).reading(held=False)["new"])
    said = os.environ.get(ROOM_ENV, "")
    if not said.isdigit():
        return new
    mine = _held_by_me() if held is None else held
    return int(said) if mine is None else int(mine) + new
