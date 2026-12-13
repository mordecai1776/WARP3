# WARP3/warp2/room/budget.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/budget.py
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
#    (BUILD_LOG 2282) Each reading also says free_known (whether free could be
#    read at all) and free_from (which was tighter: "RAM", "commit headroom",
#    or "given" by a test), so a free of nought is never two things at once.
#    (BUILD_LOG 2905) held_by names what held is made of - the house, the model
#    servers, the rest of the warp - from the same walk; None when held was
#    left out or a test gave a plain number.
#  User intention (Andrew, 2026-11-09 17:45): "get it to be adaptive to what it
#    has access to. That way when it is on a bigger or smaller machine it can
#    still run." (BUILD_LOG 1481.)
# ============================================================================
"""One measured reading of how much memory the WARP may hold now."""
from __future__ import annotations


class Budget:
    """The room, read from the machine each time it is asked."""

    def __init__(self, free=None, owed=None, held=None, owed_to=None) -> None:
        """Intention: how each part is measured - the machine's own readings unless a test gives its own. A test that
        gives its own owed and no owed_to says nothing of whom it is kept for (BUILD_LOG 2900)."""
        self._free = free or _free_now
        self._owed = owed or _owed_now
        self._held = held or _held_now
        self._owed_to = owed_to or (_owed_to_now if owed is None else _owed_to_none)

    def reading(self, held: bool = True) -> dict:
        """Intention: free, owed, held, new and may_hold, in bytes, from one look; what the WARP holds is the
        dearest part (every process looked at - measured 0.9 s on the PC), so it can be left out (as nought)."""
        free, free_known, free_from = _free_read(self._free())
        owed = max(0, int(self._owed()))
        held, held_by = _held_read(self._held()) if held else (0, None)
        new = max(0, free - owed)
        return {"free": free, "owed": owed, "held": held, "new": new, "may_hold": held + new,
                "free_known": free_known, "free_from": free_from, "owed_to": self._owed_to(), "held_by": held_by}


def _held_read(found) -> tuple:
    """Intention (BUILD_LOG 2905): (total working set, parts by name) out of a held reading - the machine's parts
    or a test's plain number (no parts then)."""
    if isinstance(found, dict):
        return max(0, sum(int(part.get("working") or 0) for part in found.values())), found
    return max(0, int(found)), None


def _free_read(found) -> tuple:
    """Intention: (bytes, read or not, from what) out of a free reading - the machine's (bytes, name) pair or a
    test's plain number; None (unread) counts as nought room but is marked unread, never passed off as none."""
    found, source = found if isinstance(found, tuple) else (found, "given")
    if found is None:
        return 0, False, None
    return max(0, int(found)), True, source


def _free_now() -> tuple:
    """Intention: the tighter known reserve - free RAM or free commit - with its name; (None, None) when neither
    can be read."""
    from warp2.work.memory_gate import _headroom
    free, name = _headroom()
    return (free, name) if free is not None else (None, None)


def _owed_now() -> int:
    """Intention: the room the rest of the machine still needs, as the runner measures it."""
    from warp2.work.background_room import background_room
    return int(background_room().needed())


def _owed_to_now() -> dict:
    """Intention (BUILD_LOG 2900): whom the owed room is kept for - the program, its most and what it holds now - from
    the same look owed was made from (no new look). Unreadable says so, never a guess."""
    try:
        from warp2.work.background_room import background_room
        return background_room().owed_to()
    except Exception:  # fault: ok - the parts could not be read; the owed number itself still stands
        return {"name": None, "most": None, "now": None}


def _owed_to_none() -> dict:
    """Intention: a given owed (a test's) has no program behind it."""
    return {"name": None, "most": None, "now": None}


def _held_now() -> dict:
    """Intention: what the WARP's processes hold now, part by part (BUILD_LOG 2905)."""
    from warp2.room.held import WarpHeld
    return WarpHeld().parts()
