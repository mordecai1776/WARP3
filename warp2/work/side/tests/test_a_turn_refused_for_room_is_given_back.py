# WARP3/warp2/work/side/tests/test_a_turn_refused_for_room_is_given_back.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_turn_refused_for_room_is_given_back.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turns.py (SideTurns._run, refused_for_room), warp2/work/cadence.py (Cadence).
#  Description:
#    (BUILD_LOG 2290) A side step the supervisor refused because the machine had no room for it did none of its
#    work: it is not failed (no streak, no repair, no gain recorded) and its turn is given back, so it is not made to
#    wait a whole measured spacing. Seen: train_eye at 2026-11-26 16:46 UTC, refused in 5 s, then not tried for 9 h.
#    A step that really failed is still failed, and a step that ran still waits its spacing.
#  User intention (Andrew, 2026-10-25): "Concept pairs are SAVED AND RETRAINED ... round after round".
# ============================================================================
"""A turn the machine had no room for is given back, not failed."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.work.cadence import Cadence
from warp2.work.side.turns import SideTurns, refused_for_room

ROOM_REFUSED = {"outcome": "refused", "seconds": 5.0, "error": "no room for it on this machine now (needs 17705 MB; "
                "the rest of the machine needs what is free)", "value": None,
                "entry": {"outcome": "refused", "isolated": True,
                          "memory": {"needed_mb": 17705, "room_mb": 0, "free_mb": 3000, "fitted": False}}}
BROKE = {"outcome": "error", "seconds": 5.0, "error": "ValueError: bad", "value": None,
         "entry": {"outcome": "error", "isolated": True}}
RAN = {"outcome": "ok", "seconds": 5.0, "error": "", "value": None, "entry": {"outcome": "ok", "isolated": True}}


class _Costs:
    """Intention: a timing record that says the step costs 1000 s, measured."""

    def cost(self, verb):
        return {"basis": "measured", "seconds": 1000.0}


class _Pathway:
    """Intention: hands back the answer it is given."""

    def __init__(self, done):
        self.done = done

    def act(self, verb, body, **kw):
        return dict(self.done)


class _Step:
    """Intention: a plain step with no child body."""
    verb, target, produced = "train_eye", "eye", ()

    def child(self):
        return None


def _turns(done):
    """Intention: a SideTurns with only what _run needs; _learn_from noted, not run."""
    turns = SideTurns.__new__(SideTurns)
    turns.loop = SimpleNamespace(pathway=_Pathway(done))
    turns.score, turns.turns_given = 1, 0
    turns.book = SimpleNamespace(ran=lambda verb: None)
    turns.learned = []
    turns._learn_from = lambda step, got, spent: turns.learned.append(got["outcome"])
    return turns


def _run(done):
    """Intention: one turn on a fresh cadence; the cadence and the turns after it."""
    cadence = Cadence(deadlines=_Costs(), share=0.05)
    turns = _turns(done)
    turns._run(_Step(), cadence, "1")
    return cadence, turns


def test_a_refusal_for_room_is_known():
    """Intention: only the supervisor's no-room refusal is one; a broken step or a guard's refusal is not."""
    assert refused_for_room(ROOM_REFUSED)
    assert not refused_for_room(BROKE) and not refused_for_room(RAN)
    assert not refused_for_room({"outcome": "refused", "entry": {"outcome": "refused", "isolated": False}})


def test_a_turn_refused_for_room_is_given_back_and_not_failed():
    """Intention: after a no-room refusal the step is due again and nothing counted it as a failure."""
    cadence, turns = _run(ROOM_REFUSED)
    assert cadence.due("train_eye")
    assert turns.learned == []


def test_a_step_that_broke_or_ran_still_waits_and_is_judged():
    """Intention: a real failure and a real run are unchanged: judged, and the step waits its spacing."""
    for done in (BROKE, RAN):
        cadence, turns = _run(done)
        assert not cadence.due("train_eye")
        assert turns.learned == [done["outcome"]]


def test_a_given_back_turn_keeps_the_earlier_mark():
    """Intention: a step that had run before and is then refused keeps the wait it had already served."""
    cadence = Cadence(deadlines=_Costs(), share=0.05)
    cadence.took_its_turn("x")
    first = cadence._last["x"]
    cadence.took_its_turn("x")
    cadence.give_back("x")
    assert cadence._last["x"] == first
