# WARP3/warp2/work/side/tests/test_the_turn_given_is_on_the_line.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_turn_given_is_on_the_line.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turns.py (SideTurns._run, _turn_given), warp2/work/cadence.py (Cadence).
#  Description:
#    (BUILD_LOG 2447; Codex 710) A side step's journal line carries the turn it was given (turn_seconds), so its
#    seconds can be read against that and not only against its usual. Seen 2026-11-30: evolve_on_graph ran
#    9,604 s and no kept field said what turn it had. Fails on the old turns.py (no turn_seconds reaches the door).
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should use a set amount of compute and be built
#    to do so."
# ============================================================================
"""The turn a step was given is on its line."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.work.cadence import Cadence
from warp2.work.side.turns import SideTurns


class _Costs:
    """Intention: a timing record that says each step costs 10 s, measured."""

    def cost(self, verb):
        return {"basis": "measured", "seconds": 10.0}


class _Pathway:
    """Intention: keeps what each act was handed."""

    def __init__(self):
        self.calls = []

    def act(self, verb, body, **kw):
        self.calls.append((verb, kw))
        return {"outcome": "ok", "seconds": 1.0, "value": None, "entry": {"outcome": "ok"}}


class _Measured:
    """Intention: a step run here with its own turn measure."""
    verb, target, produced = "evolve_on_graph", "store:graph_play", ()

    def child(self):
        return None

    def turn_seconds(self):
        return 42.5


class _Unmeasured(_Measured):
    """Intention: a step run here with no measure of its own (the shared cap by its share)."""
    turn_seconds = None


class _OwnTurn(_Measured):
    """Intention: a step that opens its own turn; no clock is opened for it here."""
    opens_its_turn = True


def _turns(pathway):
    """Intention: a SideTurns with only what _run needs."""
    turns = SideTurns.__new__(SideTurns)
    turns.loop = SimpleNamespace(pathway=pathway)
    turns.score, turns.turns_given = 1, 0
    turns.book = SimpleNamespace(ran=lambda verb: None)
    turns._learn_from = lambda step, got, spent: None
    return turns


def _line(step):
    """Intention: what the door was handed for one turn of `step`."""
    pathway = _Pathway()
    _turns(pathway)._run(step, Cadence(deadlines=_Costs(), share=0.05), "1")
    return pathway.calls[0][1]


def test_a_steps_own_measure_is_on_its_line():
    """Intention: the step's own turn_seconds is what its line says it was given."""
    assert _line(_Measured())["turn_seconds"] == 42.5


def test_a_step_with_no_measure_says_the_shared_cap_by_its_share():
    """Intention: no measure of its own - the line says the cap the trainers share, by the step's share."""
    from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
    step = _Unmeasured()
    kw = _line(step)
    assert kw["turn_seconds"] == round(float(UNTRAINED_TURN_SECONDS) * float(step.share), 3)


def test_a_step_that_opens_its_own_turn_has_none_said_for_it():
    """Intention: no clock is opened here for it, so its line names no turn from here."""
    assert "turn_seconds" not in _line(_OwnTurn())
