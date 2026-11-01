# WARP2/projects/master/tests/test_master_centroid_training.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/tests/test_master_centroid_training.py
#  Used by   : pytest, master verification suite.
#  Uses      : projects/master/until.py, projects/master/runner.py,
#              projects/master/batches.py, projects/master/selection.py.
#  Description:
#    Tests for the Centroid Cluster Training and Eye Unification integration
#    within the Master controller.
#  User intention (Andrew, 2026-09-27):
#    "When any training hits 100% certiny when reading something it should switch
#    from a little data out to a big data in style... and if it is training and
#    it hits this it trains like this on all of its data in that thing like this.
#    this will be how all training is done but expecialy for the eye and the master"
#    "it should also do this each training round."
#    "also make sure all eye networks are always trying to murge into one. but always keep networks for each concept"
# ============================================================================
from __future__ import annotations

from pathlib import Path

from batches import Batches
from runner import MasterRunner
from selection import Example
import trust
import until


def _sound():
    return [trust.standing("pytest", trust.EXECUTION, 200, 0, 0)]


def _checker(passes_on=1):
    state = {"n": 0}

    def check(produced):
        state["n"] += 1
        return [
            trust.Verdict(
                "pytest",
                trust.EXECUTION,
                passed=state["n"] >= passes_on,
                ran_it=True,
            )
        ]

    return check


def test_until_triggers_centroid_expansion_on_100_percent(tmp_path: Path):
    """When until() hits 100% pass, it must expand to big data in on all data."""
    dataset = [
        {"id": f"syn_{i}", "data": f"def func_{i}(): pass", "certainty": 0.85}
        for i in range(12)
    ]
    # Exemplar
    dataset[0]["certainty"] = 1.0

    def attempt(number, complaints):
        return "def func_0(): pass"

    settled = until.until(
        attempt,
        _checker(1),
        _sound(),
        data_pool=dataset,
        label="python_syntax",
        state_dir=tmp_path / "state",
    )

    assert settled.worked is True
    assert settled.outcome == until.PASSED
    assert settled.cluster_result is not None
    assert settled.cluster_result["mode"] == "big_data_in"
    assert settled.cluster_result["label"] == "python_syntax"
    assert settled.cluster_result["admitted_count"] >= 10
    assert "training_blocks_made" in settled.cluster_result


def test_master_runner_stage_eval_at_100_triggers_expansion(tmp_path: Path):
    """When MasterRunner evaluates a stage with 100% accuracy, it triggers centroid cluster expansion."""
    runner = MasterRunner(state_dir=tmp_path / "state")

    truth_stage_0 = {f"model_{i}": f"role_{i}" for i in range(15)}
    pred_stage_0 = dict(truth_stage_0)  # 100% recall

    score = runner.evaluate_stage_0(pred_stage_0, truth_stage_0)
    assert score == 1.0

    # Ensure evaluation history recorded cluster training
    assert len(runner.history) >= 1
    last_eval = runner.history[-1]
    assert last_eval["passed"] is True
    assert "cluster_training" in last_eval
    c_res = last_eval["cluster_training"]
    assert c_res["mode"] == "big_data_in"
    assert c_res["total_candidates"] == 15
    assert c_res["admitted_count"] == 15


def test_master_runner_training_round(tmp_path: Path):
    """MasterRunner.run_training_round runs cluster expansions and eye merge growth."""
    runner = MasterRunner(state_dir=tmp_path / "state")

    batches = Batches()
    for i in range(8):
        batches.add(
            Example(
                specialty="astronomy",
                body=f"orbital calculation {i}",
                passed=True,
                band="ordinary",
            )
        )
    for i in range(6):
        batches.add(
            Example(
                specialty="genomics",
                body=f"sequence alignment {i}",
                passed=True,
                band="ordinary",
            )
        )

    res = runner.run_training_round(batches=batches)
    assert res["status"] == "completed"
    assert len(res["cluster_expansions"]) >= 2
    # Verify both specialties underwent big data in expansion
    labels = {c["label"] for c in res["cluster_expansions"]}
    assert "astronomy" in labels
    assert "genomics" in labels
    assert "eye_merged" in res
