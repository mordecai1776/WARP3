# WARP2/warp2/room/mine.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/room/mine.py
#  Used by   : warp2/room/inline.py (the room left after a step run inside
#              the runner); warp2/record/supervisor.py and
#              projects/behemoth_eye/eye/keeping.py read ROOM_ENV; any step
#              that sizes its own work (how many pairs, how big a batch, how
#              many layers at a time).
#  Uses      : warp2/room/budget.py.
#  Description:
#    THE ROOM THIS PROCESS WAS GIVEN. A step's child is handed the room it
#    runs fenced to (in WARP2_ROOM_BYTES, set as it starts), so the work
#    inside can size itself to it: more room, bigger pieces; less room,
#    smaller ones. Outside a child (the runner, a test) it is what a new
#    piece of work may take now, measured when asked.
#  User intention (Andrew, 2026-11-09 18:37): "it needs to be able to be
#    adaptive ... it needs to do checks, and if it doesn't have enough, it
#    needs to adjust. If it has more, it needs to adjust to that ... adaptive
#    all the way down to the hardware." (BUILD_LOG 1482.)
# ============================================================================
"""The room this process was given, so the work in it can size itself."""
from __future__ import annotations

import os

# Intention: where a child finds the room it was given.
ROOM_ENV = "WARP2_ROOM_BYTES"


def my_room() -> int:
    """Intention: the bytes this process may use - as handed to it, else what a new piece of work may take now."""
    said = os.environ.get(ROOM_ENV, "")
    if said.isdigit():
        return int(said)
    from warp2.room.budget import Budget
    return Budget().reading(held=False)["new"]
