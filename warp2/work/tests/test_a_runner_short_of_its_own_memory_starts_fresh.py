# WARP3/warp2/work/tests/test_a_runner_short_of_its_own_memory_starts_fresh.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_a_runner_short_of_its_own_memory_starts_fresh.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/memory_gate.py (wait_for_headroom, own_memory_is_what_is_short),
#              warp2/given/skill_concepts.py (SkillConcepts).
#  Description:
#    BUILD_LOG 2300. Checks: with room, the gate does nothing; short, and grown by more than is short, the process
#    asks for its own fresh start and ends with the reload's word; on its first time at the gate it never does (it
#    waits); short because others hold the memory, it waits; a fresh start that cannot be asked leaves the old wait;
#    the skills' Eye is asked for each time and never kept (an Eye let go is not held beside the new one).
#  User intention (Andrew, 2026-11-26 20:36): "it should not ever have to paws for ram"; 22:07: "Get all of it done
#    and working".
# ============================================================================
from __future__ import annotations

import pytest

from warp2.work import memory_gate as gate

GB = 2**30


class _Stop:
    def raised(self) -> bool:
        return False


class _Own:
    def give_back(self) -> dict:
        return {"before": 0, "after": 0, "freed": 0}


@pytest.fixture()
def at_the_gate(monkeypatch):
    """Intention: a gate that has seen nothing, with the machine's readings given by the test."""
    monkeypatch.setattr(gate, "_SEEN", {"calls": 0, "first_private": None})
    monkeypatch.setattr(gate, "floor_bytes", lambda: 4 * GB)
    monkeypatch.setattr(gate, "CHECK_SECONDS", 0.0)

    def machine(frees: list, private: int) -> None:
        looks = list(frees)
        monkeypatch.setattr(gate, "_headroom", lambda: (looks.pop(0) if len(looks) > 1 else looks[0], "RAM"))
        monkeypatch.setattr(gate, "_own_private", lambda: private)
    return machine


def test_grown_by_what_is_short_it_starts_fresh_and_not_on_its_first_time(at_the_gate):
    asked = []
    at_the_gate([8 * GB], 2 * GB)
    assert gate.wait_for_headroom(_Stop(), own=_Own()) == ""
    at_the_gate([1 * GB], 12 * GB)
    said = gate.wait_for_headroom(_Stop(), boundary=lambda: "a reload was requested" if asked else "", own=_Own(),
                                  start_fresh=lambda: asked.append(1))
    assert said == "a reload was requested" and asked == [1]


def test_short_on_its_first_time_at_the_gate_it_waits(at_the_gate):
    asked = []
    at_the_gate([1 * GB, 1 * GB, 9 * GB], 12 * GB)
    assert gate.wait_for_headroom(_Stop(), boundary=lambda: "", own=_Own(), start_fresh=lambda: asked.append(1)) == ""
    assert asked == []


def test_short_because_others_hold_it_it_waits(at_the_gate):
    asked = []
    at_the_gate([8 * GB], 2 * GB)
    gate.wait_for_headroom(_Stop(), own=_Own())
    at_the_gate([1 * GB, 1 * GB, 9 * GB], 3 * GB)          # grown by 1 GB, short by 3 GB
    assert gate.wait_for_headroom(_Stop(), boundary=lambda: "", own=_Own(), start_fresh=lambda: asked.append(1)) == ""
    assert asked == []


def test_a_fresh_start_that_cannot_be_asked_leaves_the_old_wait(at_the_gate):
    at_the_gate([8 * GB], 2 * GB)
    gate.wait_for_headroom(_Stop(), own=_Own())
    at_the_gate([1 * GB, 1 * GB, 9 * GB], 12 * GB)

    def refused() -> None:
        raise RuntimeError("only the runner starts itself fresh")
    assert gate.wait_for_headroom(_Stop(), boundary=lambda: "", own=_Own(), start_fresh=refused) == ""


def test_the_skills_eye_is_asked_for_each_time_and_never_kept(monkeypatch):
    import sys
    import types
    from warp2.given.skill_concepts import SkillConcepts
    opened = []

    class _WarpEye:
        @classmethod
        def for_state(cls, state):
            opened.append(object())
            return opened[-1]
    stand_in = types.ModuleType("projects.behemoth_eye.eye.warp_eye")
    stand_in.WarpEye = _WarpEye
    monkeypatch.setitem(sys.modules, "projects.behemoth_eye.eye.warp_eye", stand_in)
    skills = SkillConcepts("some state")
    first, second = skills._warp(), skills._warp()
    assert first is opened[0] and second is opened[1] and skills.warp is None     # asked each time, kept nowhere
