# WARP3/warp2/work/side/tests/test_setup_is_inside_the_step_seconds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_setup_is_inside_the_step_seconds.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/side/pairs.py (PairsStep.child), warp2/work/side/turns.py (SideTurns._run),
#              warp2/record/pathway.py (Pathway._record), warp2/work/cadence.py (Cadence).
#  Description:
#    (BUILD_LOG 2824) train_pairs chooses its pairs in the runner before its child's clock starts. That setup is
#    timed, named on the step's line ("setup": seconds and what), and counted inside the line's seconds, with the
#    body's own time beside it as "work_seconds". Fails on the old code: no setup_seconds, no "setup" on the line,
#    the door's seconds leave the setup out.
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should use a set amount of compute and be built
#    to do so." Muse 3400 (Muse's view): setup "inside and named - not inside and buried".
# ============================================================================
"""Setup a step does before its clock is on its line, named, and inside its seconds."""
from __future__ import annotations

import time
from types import SimpleNamespace

from warp2.work.cadence import Cadence
from warp2.work.side import asked_child
from warp2.work.side.pairs import PairsStep
from warp2.work.side.turns import SideTurns

ROWS = {"code": ([[{"name": "a", "weight": 1.0, "holds": []}]], ["right"], [1.0])}


class _SlowPairs:
    """Intention: a stand-in teacher whose choosing takes a moment."""

    # Intention: the made-up stand-in's choose, giving the code under test only what this test needs.
    def choose(self, limit=0):
        time.sleep(0.05)
        return ["block"], ROWS, 5, 9


def test_train_pairs_times_its_choosing(tmp_path, monkeypatch):
    """Intention: child() keeps how long choosing the pairs took, and names it."""
    monkeypatch.delenv("WARP3_PAIRS_INLINE", raising=False)
    shared = SimpleNamespace(root=tmp_path, state=tmp_path / "state", pairs=_SlowPairs(), tell=lambda *a, **k: None)
    step = PairsStep(shared)
    assert step.child() is not None
    assert step.setup_seconds >= 0.04
    assert step.setup_what == "choosing pairs"


class _Costs:
    """Intention: every step costs 10 s, measured."""

    # Intention: the made-up stand-in's cost, giving the code under test only what this test needs.
    def cost(self, verb):
        return {"basis": "measured", "seconds": 10.0}


class _Pathway:
    """Intention: keeps what each act was handed."""

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self):
        self.calls = []

    # Intention: the made-up stand-in's act, giving the code under test only what this test needs.
    def act(self, verb, body, **kw):
        self.calls.append((verb, kw))
        return {"outcome": "ok", "seconds": 1.0, "value": None, "entry": {"outcome": "ok"}}


class _Child:
    """Intention: a child step that spent 2.5 s on setup before its clock."""
    verb, target, produced = "train_pairs", "component:pairs", ()
    opens_its_turn = True
    setup_what = "choosing pairs"

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self):
        self.setup_seconds = None

    # Intention: the made-up stand-in's child, giving the code under test only what this test needs.
    def child(self):
        self.setup_seconds = 2.5
        return lambda: None

    # Intention: the made-up stand-in's before child, giving the code under test only what this test needs.
    def before_child(self):
        return None

    # Intention: the made-up stand-in's after child, giving the code under test only what this test needs.
    def after_child(self, value):
        return None


def test_the_setup_reaches_the_door_named_and_is_cleared(monkeypatch):
    """Intention: the door is handed the setup's seconds and name; the step's own note is cleared for next time."""
    monkeypatch.setattr(asked_child, "put_down_picture_work", lambda save=True: None)
    pathway = _Pathway()
    turns = SideTurns.__new__(SideTurns)
    turns.loop = SimpleNamespace(pathway=pathway)
    turns.score, turns.turns_given = 1, 0
    turns.book = SimpleNamespace(ran=lambda verb: None)
    turns._learn_from = lambda step, got, spent: None
    step = _Child()
    turns._run(step, Cadence(deadlines=_Costs(), share=0.05), "1")
    assert pathway.calls[0][1]["setup"] == {"seconds": 2.5, "what": "choosing pairs"}
    assert step.setup_seconds is None


def test_the_door_counts_setup_inside_the_seconds(tmp_path, monkeypatch):
    """Intention: the journal line's seconds hold setup + work, and work_seconds says the body's own part."""
    from warp2.record.tests.test_pathway import _pathway, _returns
    pathway = _pathway(tmp_path, monkeypatch)
    plain = pathway.act("plain", _returns, target="t", isolate=False)
    assert "work_seconds" not in plain["entry"]
    got = pathway.act("with_setup", _returns, target="t2", isolate=False,
                      setup={"seconds": 3.0, "what": "choosing pairs"})
    entry = got["entry"]
    assert entry["setup"] == {"seconds": 3.0, "what": "choosing pairs"}
    assert entry["seconds"] >= 3.0 and got["seconds"] == entry["seconds"]
    assert abs(entry["seconds"] - entry["work_seconds"] - 3.0) < 0.01
