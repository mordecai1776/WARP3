# WARP3/warp2/room/tests/test_a_process_short_of_room_gives_its_own_back_first.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_process_short_of_room_gives_its_own_back_first.py
#  Used by   : pytest.
#  Uses      : warp2/room/give_back.py (OwnMemory); warp2/work/memory_gate.py
#              (wait_for_headroom).
#  Description:
#    A process short of room gives its own memory back first: when that makes
#    the room it says so and the pass goes on; WHEN IT DOES NOT, IT STILL DOES
#    NOT WAIT (BUILD_LOG 2439) - it says the room is tight and the pass goes on
#    with the work that sizes itself to the room. With room there to begin
#    with, nothing is given back. A real process that held memory it no longer
#    points at holds less in RAM after giving back.
#  User intention (Andrew, 2026-11-10 04:14): "Why does the gui show it is
#    waiting for memory it should be adaptive" - 04:18: "Fix it".
#    (BUILD_LOG 1493.) 2026-11-29 19:00: "why does it say it was pawsed for
#    memory the memory should not work like that it should adapt to what is
#    there with what it is doing" (BUILD_LOG 2439).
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


def test_giving_back_that_makes_the_room_says_so_and_the_pass_goes_on(monkeypatch, capsys):
    machine = {"free": 2343 * MB}
    _gate(monkeypatch, machine, 2698 * MB)
    own = Giver(machine, 839 * MB)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False), own=own) == ""
    said = capsys.readouterr().out
    assert own.times == 1
    assert "Room was tight (2343 MB free RAM against 2698 MB" in said
    assert "gave back 839 MB of its own, which made the room; the pass goes on." in said
    assert "waiting" not in said


def test_still_short_it_does_not_wait_the_pass_goes_on_with_what_fits(monkeypatch, capsys):
    # Intention (Andrew, 2026-11-29 19:00): THIS IS THE WHOLE CHANGE. The room is short, giving back did not make
    # it, and the process does not sleep on memory that is not its own to give: it says the room is tight and the
    # pass takes the steps that size themselves to it (warp2/work/side/turns.py:_fits_the_room).
    machine = {"free": 500 * MB}
    _gate(monkeypatch, machine, 2000 * MB)
    own = Giver(machine, 100 * MB)
    slept = []
    monkeypatch.setattr(memory_gate.time, "sleep", lambda seconds: slept.append(seconds))
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False), boundary=lambda: "", own=own) == ""
    said = capsys.readouterr().out
    assert slept == [] and own.times == 1                      # one giving back, and no sleeping at all
    assert "Room is tight (600 MB free against 2000 MB" in said
    assert "the pass runs the work that sizes itself to the room." in said
    assert "waiting" not in said and "Paused" not in said


def test_a_reload_asked_for_while_the_room_is_made_is_taken_up(monkeypatch, capsys):
    machine = {"free": 500 * MB}
    _gate(monkeypatch, machine, 2000 * MB)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False), boundary=lambda: "reload",
                                       own=Giver(machine, 0)) == "reload"


def test_with_room_there_nothing_is_given_back(monkeypatch, capsys):
    machine = {"free": 3000 * MB}
    _gate(monkeypatch, machine, 2000 * MB)
    own = Giver(machine, 400 * MB)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False), own=own) == ""
    assert own.times == 0 and capsys.readouterr().out == ""


def test_a_stop_still_ends_the_pass_loop(monkeypatch):
    machine = {"free": 100 * MB}
    _gate(monkeypatch, machine, 2000 * MB)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: True), own=Giver(machine, 0)) == "ALL_STOP is raised"
    # Intention: the old name still works, and does the new thing (BUILD_LOG 2439).
    assert memory_gate.wait_for_headroom is memory_gate.fit_to_the_room


def test_a_real_process_says_what_it_held_before_and_after():
    own = OwnMemory()
    held = [bytearray(MB) for _ in range(64)]
    held.clear()
    gave = own.give_back()
    assert set(gave) == {"before", "after", "freed", "let_go"}
    assert gave["before"] > 0 and gave["after"] > 0
    assert gave["freed"] == max(0, gave["before"] - gave["after"])
