# WARP3/warp2/train/tests/test_honest_round_reports.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_honest_round_reports.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py (round_gain), warp2/train/finetune.py.
#  Description:
#    A training round's report says what happened: its gain is the checked
#    pass rate over its bar, a failed round is a failure, and a round that
#    taught nothing is not "completed".
#  User intention (Andrew): "everything in the warp must make steady
#    improvements" — which needs numbers that are true (checks A12, A13).
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.work.loop import round_gain


def test_the_gain_is_the_pass_rate_over_its_bar():
    done = {"status": "completed", "shown": {"scorecard": {"pass_rate": 0.70, "against": 0.65}}}
    gain, failed = round_gain(done)
    assert round(gain, 4) == 0.05 and failed == 0
    worse = {"status": "completed", "shown": {"scorecard": {"pass_rate": 0.60, "against": 0.65}}}
    assert round_gain(worse) == (0.0, 0)


def test_a_round_that_did_not_complete_is_a_failure():
    assert round_gain({"status": "error", "reason": "training child: killed"}) == (0.0, 1)
    assert round_gain(None) == (0.0, 1)


def test_the_trainer_refuses_to_call_a_round_with_no_taught_example_completed():
    text = (Path(__file__).resolve().parents[1] / "finetune.py").read_text(encoding="utf-8")
    assert "if taught_steps == 0:" in text
    assert '"carried": bool(attached.get("carried")) if carry_from else False' in text


def test_only_a_round_that_ran_its_course_uses_the_learners_turn():
    """Intention: found 2026-10-09 (check A3). A crashed round still marked
    the learner as trained on the corpus, so one crash shelved it."""
    from warp2.work.loop import round_ran_its_course
    assert round_ran_its_course({"outcome": "ok", "value": {"status": "completed"}})
    assert round_ran_its_course({"outcome": "ok", "value": {"status": "skipped"}})
    assert not round_ran_its_course({"outcome": "ok", "value": {"status": "error"}})
    assert not round_ran_its_course({"outcome": "error", "value": None})
    assert not round_ran_its_course(None)


def test_a_graduated_model_is_found_in_the_roster_however_it_is_spelled():
    """Intention: found 2026-10-09 (check A7): "qwen3-1.7b" never matched
    "qwen3:1.7b", so a promotion never reached the roster."""
    from warp2.train.runner import same_model
    assert same_model("qwen3-1.7b", "qwen3:1.7b")
    assert same_model("Qwen2.5-Coder-1.5B-Instruct", "qwen2.5-coder-1.5b-instruct")
    assert not same_model("qwen3:4b", "qwen3:1.7b")
    assert not same_model("", "")
