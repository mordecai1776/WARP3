# WARP3/warp2/room/tight.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tight.py
#  Used by   : warp2/work/memory_gate.py (what it says instead of waiting),
#              warp2/work/side/turns.py (which steps may take a turn when the
#              room is short), warp2/room/tests/.
#  Uses      : warp2/work/memory_gate.py (free_physical_bytes,
#              free_commit_bytes, floor_bytes - the machine's own readings and
#              the room the warp leaves the rest of the machine).
#  Description:
#    IS THERE ROOM FOR MORE WORK RIGHT NOW, AND HOW MUCH IS SHORT. One reading,
#    taken at the moment it is asked for, never kept: the smaller of free RAM
#    and free commit headroom against the floor the warp leaves the rest of the
#    machine. "Tight" does not mean stop - it means the next piece of work must
#    be one that sizes itself to what is there.
#    NOTHING HERE WAITS. That is the whole point of this file: the warp used to
#    sleep between passes until the rest of the machine gave memory back, and
#    say "Paused for memory" in the window while it did. A machine that is busy
#    may never give it back, and the warp has work it could do in any room at
#    all.
#  User intention (Andrew, 2026-11-29 19:00): "why does it say it was pawsed
#    for memory the memory should not work like that it should adapt to what is
#    there with what it is doing." 2026-11-26 20:36: "it should not ever have to
#    paws for ram." 2026-11-10 04:14: "it should be adaptive."
#    BUILD_LOG 2439.
# ============================================================================
"""Whether there is room for more work now, and how much is short - a reading, never a wait."""
from __future__ import annotations


def room_now() -> dict:
    """Intention: {free, floor, short_by, tight, known} as they are this moment. A machine that cannot say what is
    free is never called tight: the warp does not narrow its work on a guess."""
    from warp2.work.memory_gate import floor_bytes, free_commit_bytes, free_physical_bytes
    known = [one for one in (free_physical_bytes(), free_commit_bytes()) if one is not None]
    free = min(known) if known else None
    floor = int(floor_bytes())
    if free is None or floor <= 0:
        return {"free": free, "floor": floor, "short_by": 0, "tight": False, "known": bool(known)}
    short = max(0, floor - int(free))
    return {"free": int(free), "floor": floor, "short_by": short, "tight": short > 0, "known": True}


def tight() -> bool:
    """Intention: the one word the step chooser asks for - is the room short right now."""
    return bool(room_now()["tight"])
