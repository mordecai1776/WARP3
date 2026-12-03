# WARP3/warp2/room/priority.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/priority.py
#  Used by   : warp2/app/window.py (the window puts itself first), warp2/run.py (_go_owned: the runner stands
#              behind), warp2/house/server.py (the model house stands behind); `python -m warp2.room.priority
#              apply` (the processes already running, set from outside).
#  Uses      : psutil (processor and disk priority, the list of processes); ctypes (Windows' memory priority);
#              stdlib os, sys.
#  Description:
#    WHO GOES FIRST ON THE MACHINE. Windows shares three things by priority: the processor, the disk, and which
#    process's memory is pushed to the page file first when memory is short. The window is what a person
#    touches, so it goes FIRST in all three; the warp's own work (the runner, the web lane, the model house and
#    every child they start) stands BEHIND in all three - it takes what is left, and when memory is short it is
#    its memory, not the window's, that goes to the page file.
#    Measured 2026-12-02 22:55: the window ran BELOW NORMAL with low disk priority - the same as the runner it
#    watches - because the watcher that opens it runs that way and a child takes its parent's standing. So the
#    window stood behind every other program on the machine and level with the warp's heaviest work.
#    The levels are Windows' own named ones; nothing here is a number chosen. Where the machine is not Windows,
#    or a level cannot be set, what could be set is, and the answer says which.
#  User intention (Andrew, 2026-12-02 22:52): "Let's have the window take first priority and let's try to reduce
#    its requirements down to as little as we can get it down to."
# ============================================================================
"""The window first, the warp's own work behind: processor, disk and memory priority."""
from __future__ import annotations

import os
import sys

# Intention: Windows' own names for how soon a process's memory is pushed out when memory is short (winnt.h
# MEMORY_PRIORITY_*) and the call that sets it (ProcessMemoryPriority). Names of the system's, not sizes of ours.
MEMORY_LOW, MEMORY_NORMAL = 2, 5  # fault: ok Windows' MEMORY_PRIORITY_LOW and MEMORY_PRIORITY_NORMAL
PROCESS_MEMORY_PRIORITY = 0  # fault: ok Windows' PROCESS_INFORMATION_CLASS.ProcessMemoryPriority
SET_INFORMATION = 0x0200  # fault: ok Windows' PROCESS_SET_INFORMATION access right


def _set_memory_priority(pid: int, level: int) -> bool:
    """Intention: Windows told how soon this process's memory may be pushed out; whether it took."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.SetProcessInformation.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(SET_INFORMATION, False, int(pid))
    if not handle:
        return False
    try:
        wanted = wintypes.ULONG(int(level))
        return bool(kernel.SetProcessInformation(handle, PROCESS_MEMORY_PRIORITY, ctypes.byref(wanted),
                                                 ctypes.sizeof(wanted)))
    finally:
        kernel.CloseHandle(handle)


class Standing:
    """Intention: one process's standing set in all three - each on its own, so one that cannot be set does not
    stop the others - and what took."""

    def __init__(self, memory=_set_memory_priority, process=None) -> None:
        """Intention: how memory priority is set and how a process is found (a test gives its own)."""
        self.memory, self.process = memory, process

    def _of(self, pid):
        """Intention: the process, by psutil unless a test gave another way."""
        if self.process is not None:
            return self.process(pid)
        import psutil
        return psutil.Process(pid)

    def set(self, pid, processor: str, disk: str, memory: int) -> dict:
        """Intention: the three set; {"processor", "disk", "memory"}: whether each took."""
        import psutil
        took = {"processor": False, "disk": False, "memory": False}
        try:
            one = self._of(pid)
            try:
                one.nice(getattr(psutil, processor))
                took["processor"] = True
            except Exception:  # fault: ok a level that cannot be set is said in the answer; the others are still set
                pass
            try:
                one.ionice(getattr(psutil, disk))
                took["disk"] = True
            except Exception:  # fault: ok as above
                pass
        except Exception:  # fault: ok a process that has gone is answered as nothing set
            return took
        took["memory"] = bool(self.memory(int(pid if pid is not None else os.getpid()), memory))
        return took

    def first(self, pid=None) -> dict:
        """Intention: THE WINDOW - ahead of ordinary programs for the processor, level with them for the disk,
        and its memory kept as long as any program's."""
        return self.set(pid, "ABOVE_NORMAL_PRIORITY_CLASS", "IOPRIO_NORMAL", MEMORY_NORMAL)

    def behind(self, pid=None) -> dict:
        """Intention: THE WARP'S OWN WORK - behind ordinary programs for the processor and the disk, and its
        memory the first to be pushed out when memory is short."""
        return self.set(pid, "BELOW_NORMAL_PRIORITY_CLASS", "IOPRIO_LOW", MEMORY_LOW)


def window_first() -> dict:
    """Intention: this process is the window; it goes first."""
    return Standing().first(os.getpid())


def background() -> dict:
    """Intention: this process is the warp's own work; it stands behind."""
    return Standing().behind(os.getpid())


WINDOW, WORK = "warp2.app", ("warp2.control.preflight", "warp2.run", "warp2.house.server", "warp2.room.odd_jobs",
                             "warp2.research.fetch_ahead")


def which(command: str) -> str:
    """Intention: "first" for the window's own python, "behind" for the warp's own work, "" for anything else
    (the launchers and watchers hold nothing and are left as they are)."""
    words = command.split()
    if "-m" in words and words.index("-m") + 1 < len(words):
        module = words[words.index("-m") + 1]
        if module == WINDOW and "python" in os.path.basename(words[0]).lower():
            return "first"
        if module in WORK:
            return "behind"
    return ""


def apply(say=print) -> dict:
    """Intention: every process of the warp that is running now given its standing, from outside it - so the
    order holds at once, before each has been started again with the new code."""
    import psutil
    standing, done = Standing(), {"first": 0, "behind": 0}
    for one in psutil.process_iter(["pid", "cmdline"]):
        command = " ".join(one.info.get("cmdline") or [])
        role = which(command) if command else ""
        if not role:
            continue
        took = standing.first(one.info["pid"]) if role == "first" else standing.behind(one.info["pid"])
        done[role] += 1
        say(f"{one.info['pid']} {role} {took} | {command}")
    return done


if __name__ == "__main__":
    print(apply() if sys.argv[1:2] == ["apply"] else "say: apply")
