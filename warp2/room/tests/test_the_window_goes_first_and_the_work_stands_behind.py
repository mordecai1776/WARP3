# WARP3/warp2/room/tests/test_the_window_goes_first_and_the_work_stands_behind.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_window_goes_first_and_the_work_stands_behind.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/priority.py (Standing, which, MEMORY_LOW, MEMORY_NORMAL); psutil (the levels' names).
#  Description:
#    The window is set ahead for the processor, level for the disk, and its memory kept; the warp's own work is
#    set behind in all three; one level that cannot be set does not stop the others; and a running process is
#    told apart by the module it runs - the launchers and watchers are left as they are.
#  User intention (Andrew, 2026-12-02 22:52): "Let's have the window take first priority".
# ============================================================================
from __future__ import annotations

import psutil

from warp2.room.priority import MEMORY_LOW, MEMORY_NORMAL, Standing, which


class _Process:
    """Intention: a process that writes down what it was set to; `breaks` names a setting that raises."""

    def __init__(self, breaks: str = "") -> None:
        self.set, self.breaks = {}, breaks

    def nice(self, level):
        if self.breaks == "processor":
            raise PermissionError("no")
        self.set["processor"] = level

    def ionice(self, level):
        if self.breaks == "disk":
            raise PermissionError("no")
        self.set["disk"] = level


def _standing(process):
    """Intention: a standing over that process, with memory priority written down, not set."""
    memory = {}
    return Standing(memory=lambda pid, level: memory.update(pid=pid, level=level) or True,
                    process=lambda pid: process), memory


def test_the_window_goes_first_in_all_three():
    process = _Process()
    standing, memory = _standing(process)
    assert standing.first(41) == {"processor": True, "disk": True, "memory": True}
    assert process.set == {"processor": psutil.ABOVE_NORMAL_PRIORITY_CLASS, "disk": psutil.IOPRIO_NORMAL}
    assert memory == {"pid": 41, "level": MEMORY_NORMAL}


def test_the_warps_own_work_stands_behind_in_all_three():
    process = _Process()
    standing, memory = _standing(process)
    assert standing.behind(42) == {"processor": True, "disk": True, "memory": True}
    assert process.set == {"processor": psutil.BELOW_NORMAL_PRIORITY_CLASS, "disk": psutil.IOPRIO_LOW}
    assert memory == {"pid": 42, "level": MEMORY_LOW}


def test_one_level_that_cannot_be_set_does_not_stop_the_others():
    process = _Process(breaks="processor")
    standing, memory = _standing(process)
    assert standing.first(43) == {"processor": False, "disk": True, "memory": True}
    assert process.set == {"disk": psutil.IOPRIO_NORMAL}


def test_a_running_process_is_told_apart_by_the_module_it_runs():
    python = "C:/Python311/python.exe"
    assert which(f"{python} -X faulthandler -B -m warp2.app C:/tree") == "first"
    assert which("py -3.11 -X faulthandler -B -m warp2.app C:/tree") == ""          # the launcher holds nothing
    assert which(f"{python} -B -m warp2.control.preflight C:/tree") == "behind"
    assert which(f"{python} -m warp2.run web --root C:/tree") == "behind"
    assert which(f"{python} -m warp2.house.server C:/tree C:/tree/state") == "behind"
    assert which(f"{python} -B -m warp2.control.watcher C:/tree --managed") == ""    # the watcher is left as it is
    assert which("notepad.exe") == ""
