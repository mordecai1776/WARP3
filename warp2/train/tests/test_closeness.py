# WARP3/warp2/train/tests/test_closeness.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_closeness.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : warp2/train/closeness.py, warp2/train/focus.py,
#              warp2/work/side/turns.py (SideTurns.take); stdlib.
#  Description:
#    Training closest to what needs to run first goes first (BUILD_LOG
#    900): the true image is closest, then what feeds it, then the rest of
#    the Eye, then the models and the graph, then code, logic, maths and
#    games; of the steps due, the side turns run the closest; the focus
#    "closest_first" pauses nothing (only the steps the file names).
#  User intention (Andrew, 2026-10-28): "it should train the closest thing to
#    what needs to be run first". These fail on the old code (no
#    closeness.py; the turns went longest waiting first).
# ============================================================================
"""Tests for training closest first."""
from __future__ import annotations

import json
from types import SimpleNamespace

from warp2.train.closeness import closest_first, ring
from warp2.train.focus import step_paused


def test_the_rings_go_from_the_true_image_out():
    """Intention: the stage being built is closest; code, logic, maths and games farthest; other work ring 0."""
    assert ring("learn_true_image") == 1 and ring("measure_picture_concepts") == 2 and ring("train_eye") == 3
    assert ring("evolve_on_graph") == 4 and ring("learn_code") == 5 and ring("keep_outputs") == 0
    assert closest_first(["learn_code", "train_chat", "train_eye", "learn_true_image"]) == \
        ["learn_true_image", "train_eye", "train_chat", "learn_code"]


def _turns(steps):
    from warp2.work.side.turn_book import TurnBook
    from warp2.work.side.turns import SideTurns
    turns = object.__new__(SideTurns)
    turns.steps, turns.failures = steps, {}
    turns.shared = SimpleNamespace(state=None)
    turns.loop = SimpleNamespace(pathway=SimpleNamespace(stop=SimpleNamespace(raised=lambda: False)), lane=None)
    turns.book = TurnBook(None)
    turns.someone_waiting = lambda: False
    turns._run = lambda step, cadence, occurrence: step.verb
    turns._levels = {}
    return turns


def test_of_the_training_steps_none_measured_the_front_runs():
    """Intention (BUILD_LOG 903): with nothing measured and nothing run, worst times front picks the true image —
    the front — before code and chat; the step that is not training does not take the training's turn."""
    steps = [SimpleNamespace(verb=v, learning=v != "keep_outputs", urgent=lambda: False)
             for v in ("learn_code", "train_chat", "learn_true_image", "keep_outputs")]
    turns = _turns(steps)
    cadence = SimpleNamespace(minds=lambda failures: None, due=lambda verb: True)
    assert turns.take(cadence) == "learn_true_image"


def test_after_a_training_turn_the_other_work_gets_one_then_training_again():
    """Intention (BUILD_LOG 671, kept): one each — training, then the longest-waiting step that is not training."""
    steps = [SimpleNamespace(verb=v, learning=v != "keep_outputs", urgent=lambda: False)
             for v in ("learn_code", "learn_true_image", "keep_outputs")]
    turns = _turns(steps)
    cadence = SimpleNamespace(minds=lambda failures: None, due=lambda verb: True)
    assert turns.take(cadence) == "learn_true_image"
    assert turns.take(cadence) == "keep_outputs"
    assert turns.take(cadence) in ("learn_true_image", "learn_code")


def test_a_training_step_far_back_is_never_starved_and_a_proven_one_is_never_held_out():
    """Intention (Andrew, 2026-10-29): "constantly train everything" — code, run never while the true image ran just
    now, wins; a step that reads itself as good (competence 1) is still in the pool and wins once it has waited."""
    import time
    steps = [SimpleNamespace(verb=v, learning=True, urgent=lambda: False) for v in ("learn_true_image", "learn_code")]
    steps[0].competence = lambda: 0.1
    steps[1].competence = lambda: 1.0
    turns = _turns(steps)
    turns.book._at = {"learn_true_image": time.time() - 1.0, "learn_code": time.time() - 100000.0}
    cadence = SimpleNamespace(minds=lambda failures: None, due=lambda verb: True)
    assert turns.take(cadence) == "learn_code"


def test_the_closest_first_focus_pauses_only_what_it_names(tmp_path):
    """Intention: in "closest_first" every training step runs (in order); a step the file names stays paused."""
    control = tmp_path / "control"
    control.mkdir()
    (control / "training_focus.json").write_text(json.dumps({"mode": "closest_first", "paused_steps": ["learn_math"]}))
    assert not step_paused(tmp_path, "learn_code") and not step_paused(tmp_path, "evolve_on_graph")
    assert step_paused(tmp_path, "learn_math")
