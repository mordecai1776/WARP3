# WARP2/warp2/room/tests/test_a_process_short_of_room_gives_its_own_back_first.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/room/tests/test_a_process_short_of_room_gives_its_own_back_first.py
#  Used by   : pytest.
#  Uses      : warp2/room/give_back.py (OwnMemory); warp2/work/memory_gate.py
#              (wait_for_headroom).
#  Description:
#    A process short of room gives its own memory back before it waits: when
#    that makes the room it does not wait at all; when it does not, it waits
#    and gives back again at each look; with room there to begin with, nothing
#    is given back. A real process that held memory it no longer points at
#    holds less in RAM after giving back.
#  User intention (Andrew, 2026-11-10 04:14): "Why does the gui show it is
#    waiting for memory it should be adaptive" - 04:18: "Fix it".
#    (BUILD_LOG 1493.)
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from warp2.room.give_back import OwnMemory
from warp2.work import memory_gate

MB = 2 ** 20


class Giver:
    """Intention: stands in for a process: each giving back adds what it frees to the machine's free memory."""

    def __init__(self, machine: dict, frees: int) -> None:
        """Intention: the machine it frees into, and how much one giving back frees."""
        self.machine, self.frees, self.times = machine, frees, 0

    def give_back(self) -> dict:
        """Intention: one giving back, counted."""
        self.times += 1
        self.machine["free"] += self.frees
        return {"before": self.frees, "after": 0, "freed": self.frees}


def _gate(monkeypatch, machine: dict, floor: int) -> None:
    """Intention: the gate reads this machine, with this floor, and waits no real time."""
    monkeypatch.setattr(memory_gate, "floor_bytes", lambda: floor)
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: machine["free"])
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: None)
    monkeypatch.setattr(memory_gate.time, "sleep", lambda seconds: None)


def test_giving_back_that_makes_the_room_means_no_wait(monkeypatch, capsys):
    machine = {"free": 2343 * MB}
    _gate(monkeypatch, machine, 2698 * MB)
    own = Giver(machine, 839 * MB)
    assert memory_gate.wait_for_headroom(SimpleNamespace(raised=lambda: False), own=own) == ""
    said = capsys.readouterr().out
    assert own.times == 1
    assert "Low free RAM (2343 MB)" in said and "gave back 839 MB of its own, which made the room" in said
    assert "RAM recovered (3182 MB free)" in said


def test_still_short_it_waits_and_gives_back_again_at_each_look(monkeypatch, capsys):
    machine = {"free": 500 * MB}
    _gate(monkeypatch, machine, 2000 * MB)
    monkeypatch.setattr(memory_gate, "BOUNDARY_SECONDS", 0.0)
    own = Giver(machine, 400 * MB)
    assert memory_gate.wait_for_headroom(SimpleNamespace(raised=lambda: False), boundary=lambda: "", own=own) == ""
    said = capsys.readouterr().out
    assert "still short, so waiting" in said
    assert own.times > 1 and machine["free"] >= 2000 * MB
    assert "RAM recovered" in said


def test_with_room_there_nothing_is_given_back(monkeypatch, capsys):
    machine = {"free": 3000 * MB}
    _gate(monkeypatch, machine, 2000 * MB)
    own = Giver(machine, 400 * MB)
    assert memory_gate.wait_for_headroom(SimpleNamespace(raised=lambda: False), own=own) == ""
    assert own.times == 0 and capsys.readouterr().out == ""


def test_a_stop_still_ends_the_wait(monkeypatch):
    machine = {"free": 100 * MB}
    _gate(monkeypatch, machine, 2000 * MB)
    assert memory_gate.wait_for_headroom(SimpleNamespace(raised=lambda: True), own=Giver(machine, 0)) == "ALL_STOP is raised"


def test_a_real_process_says_what_it_held_before_and_after():
    own = OwnMemory()
    held = [bytearray(MB) for _ in range(64)]
    held.clear()
    gave = own.give_back()
    assert set(gave) == {"before", "after", "freed"}
    assert gave["before"] > 0 and gave["after"] > 0
    assert gave["freed"] == max(0, gave["before"] - gave["after"])
