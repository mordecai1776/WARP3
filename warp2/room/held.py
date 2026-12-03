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
        import psutil
        total = 0
        for proc in psutil.process_iter(["name", "memory_info"]):
            try:
                if self.look._ours(proc):
                    total += int(getattr(proc.info.get("memory_info"), "rss", 0) or 0)
            except Exception:  # fault: ok - a process gone mid-look holds nothing now
                continue
        return total
