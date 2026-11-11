# WARP2/warp2/room/budget.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/room/budget.py
#  Used by   : warp2/room/wait.py (whether a step fits now), the window and
#              status (what the WARP may hold).
#  Uses      : warp2/work/memory_gate.py (free RAM and free commit),
#              warp2/work/background_room.py (the room owed to the rest of the
#              machine), warp2/room/held.py.
#  Description:
#    One reading of the room, in bytes:
#      free      - the tighter of free RAM and free commit (what Windows can
#                  still give without pushing to the page file or refusing);
#      owed      - the room still owed to the largest other program seen on
#                  this machine (its most, less what it holds now);
#      held      - what the WARP's processes hold now;
#      new       - what a new piece of work may take now: free - owed;
#      may_hold  - all the WARP may hold now: held + new.
#    Nothing here is set; every part is measured when read.
#  User intention (Andrew, 2026-11-09 17:45): "get it to be adaptive to what it
#    has access to. That way when it is on a bigger or smaller machine it can
#    still run." (BUILD_LOG 1481.)
# ============================================================================
"""One measured reading of how much memory the WARP may hold now."""
from __future__ import annotations


class Budget:
    """The room, read from the machine each time it is asked."""

    def __init__(self, free=None, owed=None, held=None) -> None:
        """Intention: how each part is measured - the machine's own readings unless a test gives its own."""
        self._free = free or _free_now
        self._owed = owed or _owed_now
        self._held = held or _held_now

    def reading(self, held: bool = True) -> dict:
        """Intention: free, owed, held, new and may_hold, in bytes, from one look; what the WARP holds is the
        dearest part (every process looked at - measured 0.9 s on the PC), so it can be left out (as nought)."""
        free = max(0, int(self._free()))
        owed = max(0, int(self._owed()))
        held = max(0, int(self._held())) if held else 0
        new = max(0, free - owed)
        return {"free": free, "owed": owed, "held": held, "new": new, "may_hold": held + new}


def _free_now() -> int:
    """Intention: the tighter known reserve - free RAM or free commit; nought when neither can be read."""
    from warp2.work.memory_gate import free_commit_bytes, free_physical_bytes
    known = [b for b in (free_physical_bytes(), free_commit_bytes()) if b is not None]
    return min(known) if known else 0


def _owed_now() -> int:
    """Intention: the room the rest of the machine still needs, as the runner measures it."""
    from warp2.work.background_room import background_room
    return int(background_room().needed())


def _held_now() -> int:
    """Intention: what the WARP's processes hold now."""
    from warp2.room.held import WarpHeld
    return WarpHeld().bytes()
