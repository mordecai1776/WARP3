# WARP3/warp2/record/working.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/working.py
#  Used by   : run_tests.py (a quiet test is cut off only when it is frozen),
#              warp2/control/commands.py (a command that asked to run while it
#              works), warp2/record/children.py (a child that runs while it
#              works), warp2/control/preflight.py (the start gate's patience),
#              warp2/record/tests/test_slow_is_not_frozen.py,
#              warp2/record/tests/test_the_warps_own_work_runs_while_it_works.py.
#  Uses      : psutil (every process's parent and processor time, one pass);
#              projects/behemoth_eye/eye/save_pace.py (SavePace: how often a
#              look is worth what it costs).
#  Description:
#    SLOW IS NOT FROZEN. A clock cannot tell a thing that is working slowly
#    from one that has stopped; the processor can. Between two looks this
#    reads how much processor time a process and everything it started used,
#    and how much the usual process on this machine used in the same time
#    (the mean over every other process - most of a machine is waiting).
#    A tree that used more than the usual process is working. One that used
#    no more than the waiting crowd is not - a hung wait that polls now and
#    then looks like the crowd, not like work.
#    AND MORE THAN THE WATCHER ITSELF. On a machine where nothing else runs
#    the crowd uses nothing, and a hung wait's polling would stand above it.
#    The watcher is a measured process that does nothing but wait and look
#    (each look reads every process on the machine), so the tree must also
#    have used more than the watcher did: a wait that only polls does less
#    than the one watching it. What the watcher spends on the reading itself
#    is not counted as its waiting (BUILD_LOG 1490: measured on the PC, one
#    reading of every process costs most of a second of processor, as much
#    as a working child uses between two readings - so a child flat out on
#    one processor read as doing no more than its watcher).
#    A SET AMOUNT OF COMPUTE. The same readings add up to what the tree has
#    used in all (`total`, processor seconds). `compute_for(seconds)` is the
#    set amount a piece of work given that many seconds may use: those
#    seconds on every processor this machine has. On a free machine that is
#    the same bound as the clock; on a busy or slower one the work takes
#    longer and still gets the same amount - and a thing stuck in a loop,
#    which never looks frozen, runs out of it.
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should
#    use a set amount of compute and be built to do so. So we can use that
#    here." (BUILD_LOG 1490.)
#  User intention (Andrew, 2026-11-09 22:41): "make the time constraints more
#    adaptive and have it do checks for freezes. We should allow for long
#    times for things ... the warp seed is worth it." (BUILD_LOG 1489.)
# ============================================================================
"""Whether a process and all it started did work since the last look, read from the processor."""
from __future__ import annotations

import os
import time


def processes() -> dict:
    """Intention: {pid: (parent pid, processor seconds used so far)} for every process that can be read."""
    import psutil
    found = {}
    for proc in psutil.process_iter(["pid", "ppid", "cpu_times"]):
        times = proc.info.get("cpu_times")
        if times is None:
            continue
        found[int(proc.info["pid"])] = (int(proc.info.get("ppid") or 0), float(times.user) + float(times.system))
    return found


def compute_for(seconds: float, processors=None) -> float:
    """Intention (BUILD_LOG 1490): the set amount of compute for work given `seconds` - that long on every processor
    this machine has, in processor seconds."""
    return float(seconds) * max(1, int((processors or os.cpu_count)() or 1))


def tree_of(pid: int, seen: dict) -> set:
    """Intention: the process and everything it started, from one reading."""
    tree, grew = {int(pid)} & set(seen), True
    while grew:
        more = {p for p, (parent, _used) in seen.items() if parent in tree and p not in tree}
        grew = bool(more)
        tree |= more
    return tree


class Working:
    """One process tree, looked at again and again: did it do work since the last look."""

    def __init__(self, pid: int, read=processes, me=None) -> None:
        """Intention: the tree to watch, how the machine is read, and the watcher itself (never counted)."""
        self.pid = int(pid)
        self.read = read
        self.me = int(os.getpid() if me is None else me)
        self.used = 0.0
        self.usual = 0.0
        self.mine = 0.0
        self.total = 0.0
        self.reading = 0.0
        self.before = self._seen()
        self.reading = 0.0

    def _seen(self) -> dict:
        """Intention: one reading; nothing when the machine cannot be read."""
        began = time.process_time()
        try:
            return dict(self.read())
        except Exception:  # fault: ok - an unread machine shows no work, and the caller's own clock still runs
            return {}
        finally:
            self.reading += time.process_time() - began

    def moved(self) -> bool:
        """Intention: True when the tree used more processor since the last look than the usual process here did,
        and more than this watcher did. `used`, `usual` and `mine` keep the readings, in processor seconds, for
        whoever tells a person."""
        now, before = self._seen(), self.before
        self.before = now
        tree = tree_of(self.pid, now)
        spent = {p: used - before.get(p, (0, 0.0))[1] for p, (_parent, used) in now.items() if p in before or p in tree}
        self.used = sum(max(0.0, spent[p]) for p in tree if p in spent)
        self.total += self.used
        others = [max(0.0, s) for p, s in spent.items() if p not in tree and p != self.me]
        self.usual = sum(others) / len(others) if others else 0.0
        # Intention (BUILD_LOG 1490): the watcher's waiting is what it used apart from its own readings.
        self.mine = max(0.0, spent.get(self.me, 0.0) - self.reading) if self.me not in tree else 0.0
        self.reading = 0.0
        return self.used > max(self.usual, self.mine)


class LastWork:
    """When one process tree was last seen working, looked at as often as a look is worth.

    Intention (BUILD_LOG 1490): a look reads every process on the machine, so how often follows what a look costs
    (SavePace) - and between looks there is time for work to show.
    """

    def __init__(self, pid: int, working=None, pace=None, clock=time.monotonic) -> None:
        """Intention: the tree, what reads its work, the pace of the looks, and the clock. Made now, so the first
        reading stands from now and nothing before it is held against the tree."""
        from projects.behemoth_eye.eye.save_pace import SavePace
        self.clock = clock
        self.reader = (working or Working)(int(pid))
        self.pace = pace or SavePace(clock)
        self.seen = clock()
        self.looked = self.seen

    def at(self) -> float:
        """Intention: the clock time work was last seen; the machine is read only when a look is due."""
        if self.pace.due():
            began = self.pace.began()
            moved = self.reader.moved()
            self.pace.ended(began)
            self.looked = self.clock()
            if moved:
                self.seen = self.looked
        return self.seen

    def still_for(self, words_at: float = 0.0) -> float:
        """Intention (BUILD_LOG 1490): the seconds, up to the latest look, with neither work nor words. Stillness
        is only known at a look: the time since one says nothing, however long the next is in coming - measured on
        the PC, a working child was ended as still between two looks."""
        self.at()
        return max(0.0, self.looked - max(self.seen, float(words_at)))

    def spent(self) -> float:
        """Intention: the processor seconds the tree was seen to use, over every look so far."""
        return float(getattr(self.reader, "total", 0.0))
