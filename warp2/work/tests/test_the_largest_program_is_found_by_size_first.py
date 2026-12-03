# WARP3/warp2/work/tests/test_the_largest_program_is_found_by_size_first.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_largest_program_is_found_by_size_first.py
#  Used by   : pytest.
#  Uses      : warp2/work/background_room.py (OutsideLook.largest).
#  Description:
#    The largest program outside the WARP is found by size first: a command
#    line - the costly read - is read only for the biggest processes, going
#    down until one is not the WARP's own. Measured 2026-11-09: one look read
#    many command lines and took 8 s, stalling the window's health card.
#  User intention (Andrew, 2026-11-09 16:19): "get the health part working
#    again ... look for more things to make the warp run leaner."
#    (BUILD_LOG 1480.)
# ============================================================================
from __future__ import annotations

import os
import sys
import types

from warp2.work.background_room import OutsideLook


class _Proc:
    """Intention: a process as psutil gives it - a name, a size, a command line that counts each time it is read."""

    read = 0

    def __init__(self, pid, name, rss, line) -> None:
        """Intention: the parts the look asks for."""
        self.pid = pid
        self.info = {"name": name, "memory_info": types.SimpleNamespace(rss=rss)}
        self.line = line

    def cmdline(self):
        """Intention: counted, as this is the read that costs."""
        _Proc.read += 1
        return self.line


def test_only_the_biggest_command_lines_are_read(monkeypatch):
    """Intention: the WARP's own big process is passed over, the next biggest is the answer, and small ones are never opened."""
    procs = [_Proc(1, "tiny.exe", 10, ["tiny"]), _Proc(2, "python.exe", 900, ["python", "C:/x/WARP3/run"]),
             _Proc(3, "game.exe", 700, ["game"]), _Proc(4, "System", 5000, []),
             _Proc(os.getpid(), "me.exe", 9999, ["me"])]
    procs += [_Proc(10 + i, f"small{i}.exe", 50 + i, [f"s{i}"]) for i in range(200)]
    monkeypatch.setitem(sys.modules, "psutil", types.SimpleNamespace(process_iter=lambda attrs: iter(procs)))
    _Proc.read = 0
    assert OutsideLook("c:/x/warp2").largest() == (700, "game.exe")
    assert _Proc.read == 2
    print(f"\n  [OK] 205 processes, {_Proc.read} command lines read: the game found past the WARP's own")


def test_nothing_outside_is_nothing(monkeypatch):
    """Intention: a machine with only the WARP on it has no outside program."""
    procs = [_Proc(2, "python.exe", 900, ["C:/x/WARP3/a"])]
    monkeypatch.setitem(sys.modules, "psutil", types.SimpleNamespace(process_iter=lambda attrs: iter(procs)))
    assert OutsideLook("c:/x/warp2").largest() == (0, "")
