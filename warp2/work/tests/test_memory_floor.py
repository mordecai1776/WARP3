# WARP3/warp2/work/tests/test_memory_floor.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_memory_floor.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/work/memory_floor.py (above_floor, LowMemory),
#              warp2/work/memory_gate.py (MIN_FREE_MB), warp2/ask/until.py (Until).
#  Description:
#    The picture work stops cleanly when free memory stays under the floor,
#    after giving back what it can; the round keeps the part to take again;
#    a machine that cannot say its memory is never stopped on a guess.
#  User intention (Andrew, 2026-10-16): "yes" — give the picture maker a
#    memory limit, instead of 22 native crashes.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.ask.until import Until
from warp2.work import memory_floor, memory_gate
from warp2.work.memory_floor import LowMemory, above_floor

MB = 2 ** 20


def test_above_the_floor_the_work_goes_on(monkeypatch):
    """Intention: free memory over the floor is simply said back."""
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    assert above_floor("here", free=lambda: 4000 * MB) == 4000 * MB


def test_under_the_floor_it_gives_back_first_and_then_goes_on(monkeypatch):
    """Intention: giving back what is held can be enough — then nothing stops."""
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    readings = iter([900 * MB, 2000 * MB])
    gave = []
    monkeypatch.setattr(memory_floor, "give_back", lambda: gave.append(1))
    assert above_floor("here", free=lambda: next(readings)) == 2000 * MB and gave == [1]


def test_still_under_the_floor_it_stops_cleanly_and_says_where(monkeypatch):
    """Intention: the fix — this used to run on into a native crash; now it stops, in plain words."""
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    monkeypatch.setattr(memory_floor, "give_back", lambda: None)
    with pytest.raises(LowMemory) as stopped:
        above_floor("painter: a learning step", free=lambda: 900 * MB)
    said = str(stopped.value)
    assert "painter: a learning step" in said and "900 MB" in said and "out of memory" not in said


def test_a_machine_that_cannot_say_is_never_stopped(monkeypatch):
    """Intention: no reading is no reason to stop; a floor of 0 turns the check off."""
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    assert above_floor("here", free=lambda: None) is None
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 0)
    assert above_floor("here", free=lambda: 1) == 1


def test_a_part_stopped_for_memory_is_kept_to_be_taken_again():
    """Intention: the round says more to do, keeps the part where it stood, and tells why."""
    class Short:
        """Intention: a picture step that stops for memory."""

        def step(self, subject, state=None, wanted=None, round_no=0):
            """Intention: always stops at its first safe point."""
            raise LowMemory("painter: a learning step: 900 MB free, under the floor of 1536 MB")
    told = []
    kept = {"round": 3, "part": 2}
    said = Until(Short(), rounds=6, until_it_passes=True, one_part=True, each_part=told.append).make(
        "cat", resume={"round": 2, "wanted": ["ears"], "part_state": kept})
    assert said["how"] == "more_to_do" and said["resume"]["part_state"] == kept
    assert said["resume"]["wanted"] == ["ears"] and "900 MB free" in told[0]["said"]
