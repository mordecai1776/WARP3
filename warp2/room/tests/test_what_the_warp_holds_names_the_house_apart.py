# WARP3/warp2/room/tests/test_what_the_warp_holds_names_the_house_apart.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_what_the_warp_holds_names_the_house_apart.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : warp2/room/held.py, warp2/room/budget.py; pytest monkeypatch.
#  Description:
#    BUILD_LOG 2905. The warp's own processes are one held total. The house
#    (warp2.house.server, seen 2026-12-12 at 11.39 GB private) must be named
#    apart in it, with its working set and private bytes; the total stays the
#    same sum. Fails on the old code (no parts, no held_by).
#  User intention (Andrew, 2026-11-09 17:45): "get the ram use down to
#    reasonable levels and get it to be adaptive to what it has access to."
# ============================================================================
"""What the warp holds names the house apart from the rest."""
from types import SimpleNamespace

import psutil

from warp2.room.budget import Budget
from warp2.room.held import WarpHeld


class _Proc:
    """Intention: a process as psutil gives it - a name, a working set, private bytes, a command line."""

    def __init__(self, name, line, rss, private=None):
        """Intention: keep what psutil would give for this process."""
        self.info = {"name": name, "memory_info": SimpleNamespace(rss=rss, private=private)}
        self._line = line

    def cmdline(self):
        """Intention: the command line as given."""
        return self._line.split()


class _Look:
    """Intention: ours = any line naming the tree, or a model server by name."""

    def _ours(self, proc):
        """Intention: the same test the warp uses, on a fixed tree."""
        return "c:/tree" in " ".join(proc.cmdline()).lower() or proc.info["name"] == "ollama.exe"


PROCS = [_Proc("python.exe", "python -m warp2.house.server C:/tree C:/tree/state", 3_000, 11_000),
         _Proc("python.exe", "python C:/tree/warp2/run.py", 2_000, 5_000),
         _Proc("python.exe", "python C:/tree/web.py", 1_000, 2_000),
         _Proc("ollama.exe", "ollama serve", 500, 700),
         _Proc("chrome.exe", "chrome --x", 9_999, 9_999)]


def test_the_house_is_named_apart_and_the_total_is_unchanged(monkeypatch):
    """Intention: the house is its own part; the rest of the warp and the model servers are theirs; outside is left out."""
    monkeypatch.setattr(psutil, "process_iter", lambda attrs=None: iter(PROCS))
    held = WarpHeld(look=_Look())
    parts = held.parts()
    assert parts["house"] == {"working": 3_000, "private": 11_000, "processes": 1}
    assert parts["rest of the warp"] == {"working": 3_000, "private": 7_000, "processes": 2}
    assert parts["model servers"]["working"] == 500
    assert held.bytes() == 6_500


def test_private_bytes_unknown_are_said_unknown(monkeypatch):
    """Intention: where Windows gives no private bytes, the part says None, never a made-up nought."""
    monkeypatch.setattr(psutil, "process_iter", lambda attrs=None: iter([_Proc("python.exe", "python C:/tree/a.py", 10)]))
    assert WarpHeld(look=_Look()).parts()["rest of the warp"]["private"] is None


def test_the_room_reading_carries_the_parts():
    """Intention: a reading names what held is made of; a test's plain number has no parts."""
    parts = {"house": {"working": 4, "private": 9, "processes": 1}, "rest of the warp": {"working": 6, "private": 7,
                                                                                        "processes": 3}}
    got = Budget(free=lambda: 100, owed=lambda: 10, held=lambda: parts).reading()
    assert got["held"] == 10 and got["held_by"] == parts and got["may_hold"] == 100
    assert Budget(free=lambda: 100, owed=lambda: 10, held=lambda: 7).reading()["held_by"] is None
