# WARP3/warp2/room/give_back.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/give_back.py
#  Used by   : warp2/work/memory_gate.py (wait_for_headroom: before a wait,
#              and at each look while waiting).
#  Uses      : psutil; stdlib ctypes, gc, os.
#  Description:
#    A process of the WARP gives its own memory back to the machine. Two
#    things, both the process's own: what Python no longer points at is
#    collected, and the pages the process holds in RAM but is not touching
#    are handed to the system (Windows: its working set is emptied; Linux:
#    the allocator's free pages are returned). Nothing is lost: a page that
#    is wanted again comes back when it is touched. How much RAM the process
#    held before and after is measured and said.
#  User intention (Andrew, 2026-11-10 04:14): "Why does the gui show it is
#    waiting for memory it should be adaptive" - 04:18: "Fix it". Measured
#    that night: the web side waited 350 MB short of the room for the rest of
#    the machine while itself holding 839 MB in RAM and doing no work.
#    (BUILD_LOG 1493.)
# ============================================================================
"""A process gives back the memory it holds and is not using."""
from __future__ import annotations

import gc
import os


class OwnMemory:
    """This process's memory in RAM, and the giving back of it."""

    def in_ram(self) -> int:
        """Intention: the bytes of RAM this process holds now; 0 when it cannot be read."""
        try:
            import psutil
            return int(psutil.Process(os.getpid()).memory_info().rss)
        except Exception:  # fault: ok - a machine that cannot be read gives back all the same; only the saying is lost
            return 0

    def _hand_pages_over(self) -> None:
        """Intention: the pages held and not being touched go back to the system; each kind of machine its own way."""
        import ctypes
        if os.name == "nt":
            kernel = ctypes.windll.kernel32
            kernel.GetCurrentProcess.restype = ctypes.c_void_p
            ctypes.windll.psapi.EmptyWorkingSet(ctypes.c_void_p(kernel.GetCurrentProcess()))
            return
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except (OSError, AttributeError):  # fault: ok - a machine without this allocator call still had Python's own collected
            pass

    def give_back(self) -> dict:
        """{"before", "after", "freed"} in bytes, and "let_go" (what, bytes) for each holding let go: what was held in RAM, what is held now, and the difference.

        Intention: collected first, so what is handed over includes what was only waiting to be collected.
        """
        before = self.in_ram()
        # Intention (BUILD_LOG 2296): first, everything this process holds and can get back is let go
        # (room/lets_go.py) - what is collected and handed over next then includes it.
        # Intention (BUILD_LOG 2912; Muse 3695): what each kind let go is kept and said ("let_go": [(what, bytes)]),
        # so a give-back that leaves most of a step's growth held names which kinds went and which did not.
        let_go = []
        try:
            from warp2.room.lets_go import HOLDINGS
            let_go = list(HOLDINGS.let_go(calm=True)["let_go"])  # between pieces of work: what needs calm goes too
        except Exception:  # fault: ok - giving back is an offer; a holder that fails to let go leaves the rest as it was
            pass
        gc.collect()
        try:
            self._hand_pages_over()
        except Exception:  # fault: ok - giving back is an offer; a machine that refuses it leaves the process as it was
            pass
        after = self.in_ram()
        return {"before": before, "after": after, "freed": max(0, before - after), "let_go": let_go}
