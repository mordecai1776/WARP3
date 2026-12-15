# WARP3/warp2/work/tests/test_the_warp_leaves_room_for_the_machine.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_warp_leaves_room_for_the_machine.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/background_room.py, warp2/work/memory_gate.py (floor_bytes),
#              projects/behemoth_eye/eye/keeping.py (machine, make_room).
#  Description:
#    The warp keeps free the room the largest program outside it has needed (measured, remembered, never set);
#    the warp's own processes are not counted as outside; the Eye's pairs leave while what the machine uses plus
#    that room does not fit the machine; the runner's floor is that room. Fails on the old code (no
#    background_room; the line was this process against the whole machine; the floor was a set 1536 MB).
#    2026-11-08 17:10 (BUILD_LOG 1444; Andrew: "It says its still not running fix it"): a program that is open
#    already holds its room inside what the machine uses, so only the room it has not yet taken is kept; the tests
#    below that wanted the room kept now see the program closed. Fails on 1439's code (the open game's room was
#    asked for twice).
#  User intention (Andrew, 2026-11-08 15:39): "it needs to be an adaptive system to where it can run full tilt, but
#    it needs to ... at least leave enough for a simple game like Oxygen Not Included to run in the background."
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from warp2.work import background_room as room_module
from warp2.work import memory_gate
from warp2.work.background_room import BackgroundRoom, OutsideLook

GB = 2 ** 30


class _Look:
    """Intention: a stand-in machine - its largest outside program and its free memory, set by the test."""

    def __init__(self, largest, free, total=16 * GB):
        self.big, self.left, self.total = largest, free, total

    def largest(self):
        return self.big

    def free(self):
        return self.left, self.total


def test_the_room_is_the_largest_outside_program_seen_and_is_remembered(tmp_path):
    look = _Look((2 * GB, "OxygenNotIncluded.exe"), 10 * GB)
    room = BackgroundRoom(tmp_path / "background_room.json", look)
    room.needed()
    assert room.most == 2 * GB  # open, it holds its own room (BUILD_LOG 1444)
    look.big = (GB // 2, "notepad.exe")  # the game closed: its most is remembered, and nothing is kept for it now
    room.pace.last_end = None
    assert room.needed() == 0  # Andrew, 2026-11-11 21:03: "it should not hold water for things not running"
    again = BackgroundRoom(tmp_path / "background_room.json", look)  # across a restart
    assert again.most == 2 * GB and again.by == "OxygenNotIncluded.exe"
    look.big = (GB, "OxygenNotIncluded.exe")  # opened again, smaller than its most: room for it to grow back
    again.pace.last_end = None
    assert again.needed() == GB


def _closed(room):
    """Intention: the game seen at its most is closed now, and the next look sees that."""
    room.needed()
    room.look.big = (GB // 2, "notepad.exe")
    room.pace.last_end = None


def _smaller(room, size):
    """Intention: the game seen at its most is still running, holding less than its most; the next look sees that."""
    room.needed()
    room.look.big = (size, room.by)
    room.pace.last_end = None


def test_the_line_is_what_the_machine_uses_plus_the_room(tmp_path):
    room = BackgroundRoom(None, _Look((3 * GB, "game"), 1 * GB))
    _smaller(room, GB)  # running at 1 GB, 2 GB under its most
    held, size = room.line()
    assert size == 16 * GB and held == 15 * GB + 2 * GB and held > size  # 1 GB free, 2 GB wanted: give back
    room.look.left = 6 * GB
    held, size = room.line()
    assert held <= size  # room enough: run full tilt
    _closed(room)
    room.look.left = 1 * GB
    held, size = room.line()
    assert held == 15 * GB and held <= size  # the game closed: nothing is kept for it (BUILD_LOG 1548)


def test_the_warps_own_processes_are_not_outside(monkeypatch):
    procs = [SimpleNamespace(pid=11, info={"name": "python.exe", "memory_info": SimpleNamespace(rss=9 * GB)},
                             cmdline=lambda: ["python", "-m", "warp2.run", "C:/APEX/WARP3"]),
             SimpleNamespace(pid=12, info={"name": "MemCompression", "memory_info": SimpleNamespace(rss=3 * GB)},
                             cmdline=lambda: []),
             SimpleNamespace(pid=13, info={"name": "OxygenNotIncluded.exe",
                                           "memory_info": SimpleNamespace(rss=2 * GB)},
                             cmdline=lambda: ["C:/Games/OxygenNotIncluded.exe"])]
    import psutil
    monkeypatch.setattr(psutil, "process_iter", lambda attrs=None: iter(procs))
    assert OutsideLook("C:/APEX/WARP3").largest() == (2 * GB, "OxygenNotIncluded.exe")


def test_a_program_that_runs_a_script_is_that_script_not_the_interpreter():
    """Intention (BUILD_LOG 2943): the name, then the first word after it that is not an option, without its folder;
    a program with no such word, or whose command line will not show, is its name alone."""
    def proc(*line):
        """Intention: a process with this command line."""
        return SimpleNamespace(cmdline=lambda: list(line))

    def hidden():
        """Intention: a command line that will not show."""
        raise PermissionError("not shown")
    program = OutsideLook.program
    assert program(proc("C:/Py/python.exe", "-u", "-B", "C:\\work\\scratch\\diag.py", "out.jsonl"),
                   "python.exe") == "python.exe diag.py"
    assert program(proc("python.exe", "-m", "prob_photogrammetry.server"), "python.exe") \
        == "python.exe prob_photogrammetry.server"
    assert program(proc("C:/Games/OxygenNotIncluded.exe"), "OxygenNotIncluded.exe") == "OxygenNotIncluded.exe"
    assert program(proc("chrome.exe", "--type=renderer", "--lang=en"), "chrome.exe") == "chrome.exe"
    assert program(SimpleNamespace(cmdline=hidden), "game.exe") == "game.exe"


def test_the_largest_outside_program_is_named_by_what_it_runs(monkeypatch):
    """Intention (BUILD_LOG 2943): the look says which script the largest python is running."""
    procs = [SimpleNamespace(pid=21, info={"name": "python.exe", "memory_info": SimpleNamespace(rss=5 * GB)},
                             cmdline=lambda: ["python.exe", "-u", "C:/work/scratch/measure.py"])]
    import psutil
    monkeypatch.setattr(psutil, "process_iter", lambda attrs=None: iter(procs))
    monkeypatch.setattr(OutsideLook, "who", staticmethod(lambda proc: {}))
    assert OutsideLook("C:/APEX/WARP3").largest() == (5 * GB, "python.exe measure.py")


def test_a_small_script_is_not_kept_the_room_of_another_script(tmp_path):
    """Intention (BUILD_LOG 2943): one script held 5 GB and ended; a different script now holds half a GB - nothing
    is kept for it beyond what it holds (before, 4.5 GB was kept because both were python.exe). The first script,
    run again, is still kept the room to grow back to its own most."""
    look = _Look((5 * GB, "python.exe measure.py"), 8 * GB)
    room = BackgroundRoom(tmp_path / "background_room.json", look)
    assert room.needed() == 0 and room.most == 5 * GB
    look.big = (GB // 2, "python.exe diag.py")
    room.pace.last_end = None
    assert room.needed() == 0
    assert room.owed_to()["name"] == "python.exe diag.py" and room.owed_to()["most"] == GB // 2
    look.big = (GB // 2, "python.exe measure.py")
    room.pace.last_end = None
    assert room.needed() == 5 * GB - GB // 2


def test_the_runners_floor_is_the_measured_room(monkeypatch):
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    running = BackgroundRoom(None, _Look((4 * GB, "game"), 8 * GB))
    _smaller(running, GB)  # running, 3 GB under its most
    monkeypatch.setattr(room_module, "_ROOM", {"": running})
    assert memory_gate.floor_bytes() == 3 * GB
    _closed(running)  # measured, and the game is closed: 0 owed, not the 1536 MB fallback
    assert memory_gate.floor_bytes() == 0
    monkeypatch.setattr(room_module, "_ROOM", {"": BackgroundRoom(None, _Look((0, ""), 8 * GB))})
    assert memory_gate.floor_bytes() == 1536 * 2 ** 20  # nothing measured yet: the setting stands
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 0)
    assert memory_gate.floor_bytes() == 0  # nought still turns it off


def test_each_outside_program_keeps_its_own_measured_peak(tmp_path):
    """Intention: when a 4 GB game closes and a 2 GB browser is open at 1 GB, the browser's own 1 GB growth is still kept."""
    look = _Look((2 * GB, "chrome.exe"), 8 * GB)
    room = BackgroundRoom(tmp_path / "background_room.json", look)
    assert room.needed() == 0
    look.big = (4 * GB, "OxygenNotIncluded.exe")
    room.pace.last_end = None
    assert room.needed() == 0 and room.most == 4 * GB
    look.big = (GB, "chrome.exe")  # game closed, browser running 1 GB below its own 2 GB peak
    room.pace.last_end = None
    assert room.needed() == GB


def test_eye_pairs_leave_while_the_machine_is_short_of_the_room(monkeypatch):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from projects.behemoth_eye.eye import keeping
    look = _Look((3 * GB, "game"), 1 * GB)
    room = BackgroundRoom(None, look)
    _smaller(room, GB)  # running at 1 GB, 2 GB under its most
    monkeypatch.setattr(room_module, "_ROOM", {"": room})
    assert keeping.machine("cpu") == (15 * GB + 2 * GB, 16 * GB)
    concepts = {n: SimpleNamespace(_used=i, peek_pair=lambda: True) for i, n in enumerate("abc")}
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs=concepts))

    def release(eye, folder, name, device):
        concepts.pop(name)
        look.left += GB // 2  # each pair let go gives half a gigabyte back

    monkeypatch.setattr(keeping, "release", release)
    assert keeping.make_room(eye, Path("unused"), "cpu") == ["a", "b"]  # 1 GB free -> 2 GB: two pairs
    assert set(concepts) == {"c"}


def test_an_open_game_is_not_asked_for_its_room_twice(tmp_path):
    """Intention (BUILD_LOG 1444): Oxygen Not Included open at its most holds its own room; the WARP keeps free only
    what it may still grow by, so the runner is not left waiting for memory the machine can never have."""
    look = _Look((4 * GB, "OxygenNotIncluded.exe"), GB // 2)
    room = BackgroundRoom(tmp_path / "background_room.json", look)
    assert room.needed() == 0  # open at its most: nothing more owed
    held, size = room.line()
    assert held == 16 * GB - GB // 2 and held <= size  # the game's memory is counted once
    look.big = (3 * GB, "OxygenNotIncluded.exe")
    room.pace.last_end = None
    assert room.needed() == GB  # room for it to grow back to its most
    look.big = (GB // 2, "notepad.exe")
    room.pace.last_end = None
    assert room.needed() == 0  # closed: nothing is kept for a program that is not running (BUILD_LOG 1548)
