# WARP2/warp2/work/tests/test_only_the_side_steps_run.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_only_the_side_steps_run.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/work/loop.py (Loop.run); warp2/train/focus.py
#              (only_side_steps).
#  Description:
#    While the focus file says "only_side_steps", a pass of the loop is one
#    side turn and nothing else: no queued work is taken and no phase runs.
#    Without it, the loop runs as before.
#  User intention (Andrew, 2026-11-10 21:27, asked whether the warp should run
#    with every other step paused so only the steps that build the knowledge
#    graph run): "The first for now". BUILD_LOG 1505.
# ============================================================================
"""Only the side steps run while the focus says so."""
from __future__ import annotations

import json

from warp2.train.focus import only_side_steps
from warp2.work.loop import Loop


def _tree(tmp_path):
    """Intention: a one-file tree to run over."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: hold.\ndef hold(n):\n    return max(1, n)\n", encoding="utf-8")
    return root


def _focus(state, value: dict) -> None:
    """Intention: the focus file as a person would write it."""
    (state / "control").mkdir(parents=True, exist_ok=True)
    (state / "control" / "training_focus.json").write_text(json.dumps(value), encoding="utf-8")


def test_while_the_focus_says_so_a_pass_is_one_side_turn(tmp_path, monkeypatch):
    """Intention: no queued work is taken - pass_once is never called - and each pass reports its side turn."""
    state = tmp_path / "state"
    _focus(state, {"only_side_steps": True})
    machine = Loop(_tree(tmp_path), state, run_id="focus")
    monkeypatch.setattr(Loop, "pass_once", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("work ran")))
    turns = []
    from warp2.work.side.turns import SideTurns
    monkeypatch.setattr(SideTurns, "take", lambda self, cadence, occurrence="": turns.append(occurrence) or {"did": "a turn"})
    machine.run(passes=2, index_first=False)
    assert only_side_steps(state)
    assert len(turns) == 2


def test_without_it_the_loop_runs_as_before(tmp_path):
    """Intention: no focus file, or one that does not say so, changes nothing."""
    state = tmp_path / "state"
    assert not only_side_steps(state)
    _focus(state, {"paused_steps": ["train_eye"]})
    assert not only_side_steps(state)
