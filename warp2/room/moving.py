# WARP3/warp2/room/moving.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/moving.py
#  Used by   : warp2/record/supervisor.py (a step's child),
#              warp2/record/children.py (a watched child: a model answering, a
#              test, a command).
#  Uses      : warp2/room/{fence,budget}.py; psutil;
#              projects/behemoth_eye/eye/save_pace.py (SavePace: how often the
#              fence is worth moving, from what moving it costs).
#  Description:
#    A CHILD'S FENCE THAT MOVES WITH THE MACHINE. A child was fenced once, to
#    the room there was as it started; a long child (an install with its
#    tests, a training round) then ran for an hour inside a room measured in
#    its first second. Measured 2026-11-09 21:42: a command started with 3 GB
#    of room hit MemoryError in its tests while 8 GB stood free, and a
#    PowerShell it started could not start at all. Now, as the child runs,
#    its fence is set again to what the child and everything it started hold
#    (their private memory) plus the room a new piece of work may take now:
#    more free, a wider fence; less, a tighter one. With no room at all the
#    fence stays where it was - never pulled in to exactly what the child
#    holds. How often it moves follows what a move costs (SavePace).
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if it
#    doesn't have enough, it needs to adjust. If it has more, it needs to
#    adjust to that." 21:47: "there was just a powershell error".
#    (BUILD_LOG 1487.)
# ============================================================================
"""A child's fence, moved as the machine changes: what its tree holds plus the room there is now."""
from __future__ import annotations


def tree_bytes(pid: int) -> int:
    """Intention: the private memory of a process and everything it started; nought when it cannot be read."""
    try:
        import psutil
        proc = psutil.Process(int(pid))
        procs = [proc] + proc.children(recursive=True)
    except Exception:  # fault: ok - a child gone holds nothing now
        return 0
    total = 0
    for one in procs:
        try:
            info = one.memory_info()
            total += int(getattr(info, "private", 0) or info.rss)
        except Exception:  # fault: ok - one gone mid-look holds nothing
            continue
    return total


class MovingFence:
    """A fence around one child, set again as it runs."""

    def __init__(self, pid: int, room: int, budget=None, make=None, held=None, pace=None) -> None:
        """Intention: the child fenced to the room it was given; a test hands in its own parts."""
        from projects.behemoth_eye.eye.save_pace import SavePace
        from warp2.room.budget import Budget
        from warp2.room.fence import fence
        self.pid = int(pid)
        self.budget = budget or Budget()
        self.held = held or tree_bytes
        self.pace = pace or SavePace()
        self.fence = (make or fence)(self.pid, int(room))
        self.capped = bool(getattr(self.fence, "capped", False))
        self.last = int(room)

    def look(self) -> None:
        """Intention: the child looked at (where its peak is read by looking), and its fence moved when a move is due."""
        self.fence.look()
        if self.capped and self.pace.due():
            began = self.pace.began()
            self.move()
            self.pace.ended(began)

    def move(self) -> int:
        """Intention: the fence set to what the child's tree holds plus the room there is; left alone with no room."""
        new = self.budget.reading(held=False)["new"]
        if new <= 0:
            return 0
        self.last = self.held(self.pid) + new
        self.fence.cap(self.last)
        return self.last

    def peak(self) -> int:
        """Intention: the most the child ever used."""
        return self.fence.peak()

    def close(self) -> None:
        """Intention: the fence's handle given back."""
        self.fence.close()
