# WARP3/warp2/train/tests/test_the_weigher_checks_memory_between_readings.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_the_weigher_checks_memory_between_readings.py
#  Used by   : pytest (and the plain runner on the Linux VM — no pytest import,
#              no torch needed).
#  Uses      : warp2/train/weigher.py (Weigher.over), warp2/control/status.py
#              (status), warp2/work/memory_floor.py (LowMemory).
#  Description:
#    2026-10-17 03:31-03:44 UTC: three picture children crashed natively
#    (exit 3221225477), all while the weigher read references through the
#    Eye — work the memory floor did not reach. These tests say: the weigher
#    can be handed a check that runs before each reading, a LowMemory from it
#    stops the list between readings, and the status report says how much
#    memory Windows can still promise (commit), not only free RAM, and
#    which other programs hold the most.
#  User intention (Andrew, 2026-10-16): give the picture maker a memory limit;
#    get everything in working order.
# ============================================================================
from __future__ import annotations

from warp2.train import weigher as weigher_module
from warp2.train.weigher import Weigher
from warp2.work.memory_floor import LowMemory


class _Counting(Weigher):
    """A weigher whose readings are counted instead of asked of the Eye.

    Intention: no torch and no Eye — only the order of check and reading matters here.
    """

    def __init__(self) -> None:  # Intention: skip the Eye-backed setup on purpose.
        self.read = 0

    def weigh(self, item, doing=0.5, kin=None, now=0.0) -> float:
        """Intention: one reading, counted."""
        self.read += 1
        return 1.0


def test_the_check_runs_before_each_reading():
    """Intention: the fix — the check is asked once per item, before that item is read."""
    seen = []
    weigher = _Counting()
    weigher.over([{}, {}, {}], before_each=lambda: seen.append(weigher.read))
    assert seen == [0, 1, 2]


def test_under_the_floor_the_list_stops_between_readings():
    """Intention: a LowMemory from the check ends the list cleanly, with no reading half done."""
    weigher = _Counting()
    calls = iter([None, None, LowMemory("weigher: 400 MB free")])

    def check():
        """Intention: the third check finds the machine under the floor."""
        said = next(calls)
        if said is not None:
            raise said

    try:
        weigher.over([{}, {}, {}, {}], before_each=check)
    except LowMemory:
        assert weigher.read == 2
    else:
        raise AssertionError("LowMemory should have stopped the weighing")


def test_without_a_check_nothing_changes():
    """Intention: other callers (code training rounds) see the same normalised weights as before."""
    weighed = _Counting().over([{"a": 1}, {"b": 2}])
    assert [one["weight"] for one in weighed] == [1.0, 1.0]


def test_status_says_what_windows_can_still_promise(monkeypatch=None):
    """Intention: commit free and total appear in status.json beside free RAM."""
    from warp2.control import status as status_module
    old = status_module._powershell

    def answer(script):
        """Intention: a stand-in machine: 2 GB RAM free, 1 GB of 20 GB commit left."""
        if "Win32_OperatingSystem" in script:
            if "FreeVirtualMemory" not in script:
                return {"FreePhysicalMemory": 2048 * 1024, "TotalVisibleMemorySize": 16384 * 1024}
            return {"FreePhysicalMemory": 2048 * 1024, "TotalVisibleMemorySize": 16384 * 1024,
                    "FreeVirtualMemory": 1024 * 1024, "TotalVirtualMemorySize": 20480 * 1024}
        if "-notmatch" in script:
            return {"ProcessId": 7, "Name": "big.exe", "WorkingSetSize": 2 ** 30, "PrivatePageCount": 10 * 2 ** 30}
        return []

    status_module._powershell = answer
    try:
        said = status_module.status()
    finally:
        status_module._powershell = old
    assert said["memory_free_mb"] == 2048
    assert said["commit_free_mb"] == 1024 and said["commit_total_mb"] == 20480
    assert said["biggest_others"] == [
        {"pid": 7, "name": "big.exe", "working_mb": 1024, "private_mb": 10240,
         "parent": None, "command": ""}
    ]
    assert said["python"] == []


assert weigher_module  # Intention: the module under test is the real one, imported above.
