# WARP3/warp2/work/tests/test_the_floor_watches_commit.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_floor_watches_commit.py
#  Used by   : pytest (and the plain runner on the Linux VM — no pytest import).
#  Uses      : warp2/work/memory_floor.py (above_floor, LowMemory),
#              warp2/work/memory_gate.py (free_physical_bytes, free_commit_bytes,
#              MIN_FREE_MB).
#  Description:
#    2026-10-17 04:05 UTC: 3.5 GB of RAM free but only 328 MB of commit (what
#    Windows can still promise programs). The picture work crashed natively
#    three times that hour; the floor read RAM only, so it never stopped them.
#    These tests stand in for that machine: the floor is kept against the
#    smaller of the two.
#  User intention (Andrew, 2026-10-16): give the picture maker a memory limit.
# ============================================================================
from __future__ import annotations

from warp2.work import memory_floor, memory_gate
from warp2.work.memory_floor import LowMemory, above_floor

MB = 2 ** 20


def _machine(ram, commit):
    """Intention: put a stand-in machine in place; returns a function that puts the real one back."""
    old = (memory_gate.free_physical_bytes, memory_gate.free_commit_bytes,
           memory_gate.MIN_FREE_MB, memory_floor.give_back)
    memory_gate.free_physical_bytes = lambda: ram
    memory_gate.free_commit_bytes = lambda: commit
    memory_gate.MIN_FREE_MB = 1536
    memory_floor.give_back = lambda: None

    def undo():
        """Intention: the real readings back, whatever the test did."""
        (memory_gate.free_physical_bytes, memory_gate.free_commit_bytes,
         memory_gate.MIN_FREE_MB, memory_floor.give_back) = old
    return undo


def test_ram_free_but_commit_gone_stops_cleanly():
    """Intention: the fix — the night's machine (3.5 GB RAM, 328 MB commit) is under the floor."""
    undo = _machine(3500 * MB, 328 * MB)
    try:
        above_floor("picture work")
    except LowMemory as low:
        assert "328 MB free" in str(low)
    else:
        raise AssertionError("commit under the floor should stop the picture work")
    finally:
        undo()


def test_both_plenty_goes_on_with_the_smaller():
    """Intention: with both over the floor the work goes on, and the reading said back is the shorter one."""
    undo = _machine(5000 * MB, 3000 * MB)
    try:
        assert above_floor("picture work") == 3000 * MB
    finally:
        undo()


def test_a_machine_that_cannot_say_commit_uses_ram():
    """Intention: where commit cannot be read (not Windows) the floor is the RAM floor, as before."""
    undo = _machine(4000 * MB, None)
    try:
        assert above_floor("picture work") == 4000 * MB
    finally:
        undo()


def test_commit_is_not_read_off_windows():
    """Intention: the new reading says None rather than guess on a machine without it."""
    import os
    if os.name != "nt":
        assert memory_gate.free_commit_bytes() is None


def test_between_passes_waits_for_commit_and_keeps_boundaries_live(monkeypatch, capsys):
    """Intention: ample RAM must not start a new pass while commit is exhausted."""
    from types import SimpleNamespace
    # Intention (BUILD_LOG 1493): three looks - short, still short once its own was given back, then room.
    values = iter([533 * MB, 533 * MB, 2000 * MB])
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: 4000 * MB)
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: next(values))
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    sleeps, boundaries = [], []
    monkeypatch.setattr(memory_gate.time, "sleep", lambda seconds: sleeps.append(seconds))
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False),
        boundary=lambda: boundaries.append(True)) == ""
    # Intention (BUILD_LOG 2439): no sleeping at all now, and the boundary is still asked once, so a reload
    # asked for while the room was made is taken up between passes.
    assert sleeps == [] and boundaries == [True]
    from warp2.progress.health import _memory_said
    log = capsys.readouterr().out
    assert "commit headroom against" in log or "Room was tight" in log or "Room is tight" in log
    said = _memory_said(log)["last"]
    assert said and said["waiting"] is False


def test_commit_wait_honors_stop_and_reload(monkeypatch):
    """Intention: low commit cannot prevent stopping or reloading the loop."""
    from types import SimpleNamespace
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: 4000 * MB)
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: 533 * MB)
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: True)) == "ALL_STOP is raised"
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False),
        boundary=lambda: "reload") == "reload"


def test_between_passes_unknown_readings_do_not_invent_pressure(monkeypatch):
    """Intention: retain RAM-only platforms and allow an unknown machine to continue."""
    from types import SimpleNamespace
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: None)
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: 4000 * MB)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False)) == ""
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: None)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False)) == ""
