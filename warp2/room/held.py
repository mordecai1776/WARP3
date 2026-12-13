# WARP3/warp2/room/held.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/held.py
#  Used by   : warp2/room/budget.py (what the WARP holds now).
#  Uses      : psutil; warp2/work/background_room.py (OutsideLook: which
#              processes are the WARP's own).
#  Description:
#    The memory every WARP process holds now: the working sets of every
#    process whose command line names the WARP3 folder (the runner, its
#    children, the web server, the window, tests), and the model servers it
#    asks (Ollama's). Measured 2026-11-09:
#    reading every command line on the PC took 0.02 s for 298 processes.
#    (BUILD_LOG 2905) The same walk also names its parts: the house (the
#    warp's own model house, warp2.house.server - seen 2026-12-12 at 11.39 GB
#    private), the model servers, and the rest of the warp, each with its
#    working set and, where Windows gives it, its private bytes. The house is
#    the warp's own, so it is never "outside"; now it is named apart, not lost
#    in one total. The total is the same sum it always was.
#  User intention (Andrew, 2026-11-09 17:45): "get the ram use down to
#    reasonable levels and get it to be adaptive to what it has access to."
#    (BUILD_LOG 1481.)
# ============================================================================
"""The memory the WARP's own processes hold now."""
from __future__ import annotations


class WarpHeld:
    """What the WARP's processes hold now, in bytes of working set."""

    def __init__(self, look=None) -> None:
        """Intention: the same test of "ours" the room for the machine uses."""
        from warp2.work.background_room import OutsideLook
        self.look = look or OutsideLook()

    def bytes(self) -> int:
        """Intention: the sum of every WARP process's working set; a process gone mid-look is skipped."""
        return sum(part["working"] for part in self.parts().values())

    def parts(self) -> dict:
        """Intention (BUILD_LOG 2905): one walk, each of the WARP's processes put under its part's name, with working
        set, private bytes (None where Windows does not give them) and how many processes; a process gone mid-look
        is skipped."""
        import psutil
        found = {}
        for proc in psutil.process_iter(["name", "memory_info"]):
            try:
                if not self.look._ours(proc):
                    continue
                memory = proc.info.get("memory_info")
                part = found.setdefault(_part_of(proc), {"working": 0, "private": 0, "processes": 0})
                part["working"] += int(getattr(memory, "rss", 0) or 0)
                private = getattr(memory, "private", None)
                part["private"] = None if private is None or part["private"] is None else part["private"] + int(private)
                part["processes"] += 1
            except Exception:  # fault: ok - a process gone mid-look holds nothing now
                continue
        return found


def _part_of(proc) -> str:
    """Intention (BUILD_LOG 2905): which part of the warp a process of its own is - the house by its module name,
    a model server by its program name, everything else (runner, children, web, window, tests) the rest."""
    from warp2.work.background_room import WARP_SERVERS
    name = str((getattr(proc, "info", None) or {}).get("name") or "").lower()
    if name in WARP_SERVERS:
        return "model servers"
    try:
        line = " ".join(proc.cmdline() or []).lower()
    except Exception:  # fault: ok - a line that cannot be read is filed with the rest, never guessed as the house
        line = ""
    return "house" if "warp2.house.server" in line else "rest of the warp"
