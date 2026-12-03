# WARP3/warp2/work/side/tests/test_the_put_down_is_on_the_line.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_put_down_is_on_the_line.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turns.py (SideTurns._run), warp2/work/side/eye_debt.py (EyeDebt),
#              warp2/work/cadence.py (Cadence).
#  Description:
#    (BUILD_LOG 2415) The runner's put-down of its Eye before a child (before_child) is said on the child step's
#    journal line, apart from the step's own seconds: what it took and which steps left the Eye's save held back.
#    Seen 2026-11-29: train_eye's put-down took 4,357 s and its line said "refused, 6 s". Fails on the old turns.py
#    (no put_down reaches the door).
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should use a set amount of compute and be built
#    to do so."
# ============================================================================
"""The put-down before a child is on that step's line, with who left it to pay."""
from __future__ import annotations

import sys
import time
import types
from types import SimpleNamespace

from warp2.work.cadence import Cadence
from warp2.work.side.turns import SideTurns

EYE = "projects.behemoth_eye.eye.warp_eye"


class _Costs:
    """Intention: a timing record that says each step costs 10 s, measured."""

    def cost(self, verb):
        return {"basis": "measured", "seconds": 10.0}


class _Pathway:
    """Intention: keeps what each act was handed; a plain step's body is run, as the door runs it."""

    def __init__(self):
        self.calls = []

    def act(self, verb, body, **kw):
        self.calls.append((verb, kw))
        if callable(getattr(body, "run_here", None)):
            body.run_here()
        return {"outcome": "ok", "seconds": 1.0, "value": None, "entry": {"outcome": "ok"}}


class _Held:
    """Intention: an open Eye with only `unsaved`."""
    unsaved = False


class _Trainer:
    """Intention: a step run in the runner that leaves the Eye's save held back."""
    verb, target, produced = "teach_eye_what_was_made", "eye", ()

    def __init__(self, eye):
        self.eye = eye

    def child(self):
        return None

    def run_here(self):
        self.eye.unsaved = True


class _Child:
    """Intention: a step whose body runs in a child; its put-down takes a moment and saves the held-back Eye."""
    verb, target, produced = "train_eye", "eye", ()
    opens_its_turn = True

    def __init__(self, eye):
        self.eye = eye

    def child(self):
        return lambda: None

    def before_child(self):
        time.sleep(0.05)
        self.eye.unsaved = False

    def after_child(self, value):
        return None


def _turns(pathway):
    """Intention: a SideTurns with only what _run needs."""
    turns = SideTurns.__new__(SideTurns)
    turns.loop = SimpleNamespace(pathway=pathway)
    turns.score, turns.turns_given = 1, 0
    turns.book = SimpleNamespace(ran=lambda verb: None)
    turns._learn_from = lambda step, got, spent: None
    return turns


def _with_eye(monkeypatch):
    """Intention: a stand-in for the Eye's module with one open Eye in its registry."""
    held = _Held()
    module = types.ModuleType(EYE)
    module._registry = lambda: {"home": held}
    monkeypatch.setitem(sys.modules, EYE, module)
    return held


def test_the_put_down_is_on_the_child_steps_line_with_who_owed_it(monkeypatch):
    """Intention: the trainer held the save back; the child step's line says the put-down's seconds and the trainer."""
    held = _with_eye(monkeypatch)
    pathway = _Pathway()
    turns, cadence = _turns(pathway), Cadence(deadlines=_Costs(), share=0.05)
    turns._run(_Trainer(held), cadence, "1")
    turns._run(_Child(held), cadence, "1")
    trainer_kw, child_kw = pathway.calls[0][1], pathway.calls[1][1]
    assert "put_down" not in trainer_kw
    said = child_kw["put_down"]
    assert said["for"] == "train_eye"
    assert said["owed_by"] == ["teach_eye_what_was_made"]
    assert said["seconds"] >= 0.04


def test_a_second_put_down_owes_nothing_new(monkeypatch):
    """Intention: once paid, the debt is gone: the next child's put-down names no one."""
    held = _with_eye(monkeypatch)
    pathway = _Pathway()
    turns, cadence = _turns(pathway), Cadence(deadlines=_Costs(), share=0.05)
    turns._run(_Trainer(held), cadence, "1")
    turns._run(_Child(held), cadence, "1")
    turns._run(_Child(held), cadence, "2")
    assert pathway.calls[2][1]["put_down"]["owed_by"] == []


def test_with_no_eye_loaded_no_one_is_named(monkeypatch):
    """Intention: a runner that never loaded the Eye names no one, and the put-down is still timed."""
    monkeypatch.delitem(sys.modules, EYE, raising=False)
    pathway = _Pathway()
    turns, cadence = _turns(pathway), Cadence(deadlines=_Costs(), share=0.05)
    turns._run(_Child(_Held()), cadence, "1")
    said = pathway.calls[0][1]["put_down"]
    assert said["owed_by"] == [] and said["seconds"] >= 0.0
