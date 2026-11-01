# WARP2/projects/master/tests/test_runner.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/tests/test_runner.py
#  Used by   : the proof runner, gate, and pytest.
#  Uses      : projects/master/runner.py, projects/master/curriculum.py.
#  Description:
#    Tests for the master curriculum evaluation runner.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from runner import MasterRunner, evaluate_split
from curriculum import STAGES, THRESHOLD


def test_evaluate_split_scoring():
    ground_truth = {"q1": "a", "q2": "b", "q3": "c", "q4": "d"}
    predictions = {"q1": "a", "q2": "b", "q3": "wrong", "q4": "d"}
    score = evaluate_split(predictions, ground_truth)
    assert score == 0.75

    empty_score = evaluate_split({}, {})
    assert empty_score == 0.0

    perfect_score = evaluate_split(ground_truth, ground_truth)
    assert perfect_score == 1.0


def test_master_runner_advancement(tmp_path):
    runner = MasterRunner(state_dir=tmp_path / "state")
    standing_initial = runner.current_standing()
    assert len(standing_initial) == len(STAGES)
    assert runner.next_actionable_stage().stage.number == 0

    # Stage 0: the machine
    truth_stage_0 = {f"model_{i}": f"role_{i}" for i in range(100)}
    pred_stage_0 = dict(truth_stage_0)  # 100% accuracy
    score_0 = runner.evaluate_stage_0(pred_stage_0, truth_stage_0)
    assert score_0 >= THRESHOLD["exact"]
    assert runner.next_actionable_stage().stage.number == 1

    # Stage 1: the tree
    truth_stage_1 = {f"sym_{i}": f"file_{i}.py" for i in range(100)}
    pred_stage_1 = dict(truth_stage_1)
    score_1 = runner.evaluate_stage_1(pred_stage_1, truth_stage_1)
    assert score_1 >= THRESHOLD["exact"]
    assert runner.next_actionable_stage().stage.number == 2

    # Stage 2: the record
    truth_stage_2 = {f"unit_{i}": "closed" for i in range(100)}
    pred_stage_2 = dict(truth_stage_2)
    score_2 = runner.evaluate_stage_2(pred_stage_2, truth_stage_2)
    assert score_2 >= THRESHOLD["exact"]
    assert runner.next_actionable_stage().stage.number == 3

    # Snapshot and publish
    snap = runner.snapshot()
    assert snap["project"] == "master"
    assert snap["passed_stages"] == 3
    assert snap["active_stage"] == 3

    out_file = tmp_path / "master_run.json"
    published = runner.publish(out_file)
    assert published.is_file()
    loaded = json.loads(published.read_text(encoding="utf-8"))
    assert loaded["passed_stages"] == 3
