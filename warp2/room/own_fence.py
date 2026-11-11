# WARP2/warp2/room/own_fence.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/room/own_fence.py
#  Used by   : warp2/house/server.py (the model house fences itself),
#              warp2/app/main.py (the window fences itself).
#  Uses      : warp2/room/{fence,budget}.py; psutil.
#  Description:
#    A LONG-LIVED PROCESS FENCED TO ITS OWN ROOM. A step's child is fenced once,
#    by its parent, to the room it was given. A process that lives for hours
#    (the window, the model house) fences itself instead, and moves the fence
#    as the machine changes: what it holds now (its private memory - what
#    Windows counts against a job) plus the room a new piece of work may take
#    now. More free memory, a wider fence; a game opened, a tighter one - so
#    it can never push the machine into the page file. With no room at all
#    the fence stays where it was last set - it is never pulled in to exactly
#    what the process holds, which would refuse its very next allocation
#    (BUILD_LOG 1487). Where the machine has no fences (not Windows) nothing
#    is capped.
#  User intention (Andrew, 2026-11-09 17:45): "adapt this to the gui and all of
#    the models". 18:37: "if it doesn't have enough, it needs to adjust. If it
#    has more, it needs to adjust to that." (BUILD_LOG 1485.)
# ============================================================================
"""A long-lived process's own fence: what it holds plus the room there is, moved as the machine changes."""
from __future__ import annotations

import os


def held_bytes() -> int:
    """Intention: this process's private memory (its working set where private cannot be read); nought when unread."""
    try:
        import psutil
        info = psutil.Process().memory_info()
        return int(getattr(info, "private", 0) or info.rss)
    except Exception:  # fault: ok - an unread size leaves the fence where it is
        return 0


class OwnFence:
    """This process's fence, set again whenever asked."""

    def __init__(self, budget=None, held=None, make=None) -> None:
        """Intention: a fence around this process where the machine has fences; a test gives its own parts."""
        from warp2.room.budget import Budget
        from warp2.room.fence import fence
        self.budget = budget or Budget()
        self.held = held or held_bytes
        self.fence = (make or fence)(os.getpid(), self.size())

    def size(self) -> int:
        """What this process holds plus what a new piece of work may take now; nought (no cap) with no room at all.

        Intention (BUILD_LOG 1487, measured 2026-11-09 21:42: a process fenced while the machine had no room was
        capped at exactly what it held, and its next allocation raised MemoryError): THE FENCE IS NEVER PULLED IN TO
        THE PROCESS'S OWN SKIN. With no room at all there is nothing to measure a fence by, so none is set here.
        """
        new = self.budget.reading(held=False)["new"]
        return self.held() + new if new > 0 else 0

    def again(self) -> int:
        """Intention: the fence moved to the room there is now; with no room at all it stays where it was last set.
        The size set (nought where nothing was set)."""
        if not getattr(self.fence, "capped", False):
            return 0
        size = self.size()
        if size > 0:
            self.fence.cap(size)
        return size
