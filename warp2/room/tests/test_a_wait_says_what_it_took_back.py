# WARP3/warp2/room/tests/test_a_wait_says_what_it_took_back.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_wait_says_what_it_took_back.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/memory_gate.py (wait_for_headroom, WaitTally).
#  Description:
#    A wait for memory ends with one row: what the process gave back in all,
#    what it took back while waiting (its own RAM rising again between
#    givings back), and how long it waited. Fails on the code before
#    BUILD_LOG 1496, whose "recovered" line said none of this.
#  User intention (Andrew, 2026-11-10 04:14): "Why does the gui show it is
#    waiting for memory it should be adaptive" - 04:18: "Fix it". The churn
#    row (Muse-1567, agreed Claude-458) shows whether giving back held.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from warp2.work import memory_gate

MB = 2 ** 20


class Regrower:
    """Intention: stands in for a process that gives back 300 MB and grows 200 MB of it back before the next look."""

    def __init__(self, machine: dict) -> None:
        """Intention: the machine it frees into; it holds 1000 MB to begin with."""
        self.machine, self.held, self.times = machine, 1000 * MB, 0

    def give_back(self) -> dict:
        """Intention: one giving back; after it, 200 MB is taken back again before the next."""
        self.times += 1
        before = self.held
        after = before - 300 * MB
        self.machine["free"] += 100 * MB
        self.held = after + 200 * MB
        return {"before": before, "after": after, "freed": before - after}


def _gate(monkeypatch, machine: dict, floor: int) -> None:
    """Intention: the gate reads this machine, with this floor, and waits no real time."""
    monkeypatch.setattr(memory_gate, "floor_bytes", lambda: floor)
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: machine["free"])
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: None)
    monkeypatch.setattr(memory_gate.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(memory_gate, "BOUNDARY_SECONDS", 0.0)


def test_the_row_says_what_was_given_back_and_what_came_back(monkeypatch, capsys):
    # Intention (BUILD_LOG 2439): there is one making of room now, not a wait with a look every few seconds, so
    # the row is what that one making came to. A giving back the process takes straight back is churn, not room,
    # and the row still says so.
    machine = {"free": 1000 * MB}
    _gate(monkeypatch, machine, 1250 * MB)
    own = Regrower(machine)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False), boundary=lambda: "", own=own) == ""
    said = capsys.readouterr().out
    assert own.times == 1
    assert "gave back 300 MB in all, took back 0 MB of it, in 0 s" in said
    assert "Room is tight (1100 MB free against 1250 MB" in said
    assert "waiting" not in said


def test_a_giving_back_that_made_the_room_says_what_it_gave(monkeypatch, capsys):
    machine = {"free": 1000 * MB}
    _gate(monkeypatch, machine, 1050 * MB)
    own = Regrower(machine)
    memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False), own=own)
    said = capsys.readouterr().out
    assert "gave back 300 MB of its own, which made the room; the pass goes on." in said
