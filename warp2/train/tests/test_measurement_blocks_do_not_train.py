# WARP3/warp2/train/tests/test_measurement_blocks_do_not_train.py
# Pathway   : WARP3/warp2/train/tests/test_measurement_blocks_do_not_train.py
# Used by   : pytest (warp2/run_tests.py).
# Uses      : block_sides, training_blocks, outputs_web; isolated records only.
# Description: only a held-out check stays out of training; candidate checks, benchmark checks and fleet trials are
#   things that have been done, so they train (BUILD_LOG 936; Codex 237's wider exclusion is in
#   archive/2026-10-29_everything_done_trains/).
# User intention (Andrew, 2026-10-29): "All of the things that have been done should be training. So there should be
#   no lack of that." The held-out check is the ruler the training is measured with; training on the ruler breaks it.
from types import SimpleNamespace

from warp2.train.block_sides import sides
from warp2.train.training_blocks import TrainingBlock, TrainingBlockIngestor


def _block(kind="build", block_id="out-one"):
    """Intention: a graded answer-shaped fixture, without production data."""
    return TrainingBlock(block_id=block_id, domain="code", subject="fixture", intent="an answer",
                         positive="answer words", negative="", weight=1.0,
                         features={"passed": True}, provenance={"kind": kind})


def test_only_a_held_out_check_is_kept_out_of_the_examples():
    """Intention: a held-out check cannot become a right or wrong side; a candidate check and a benchmark check can."""
    assert sides(_block("held-out check")) == []
    assert sides(_block("check")), "a candidate check is a thing that was done"
    assert sides(_block("benchmark check")), "a benchmark check is a thing that was done"
    assert sides(_block("test")), "ordinary code-test work remains available"
    marked = _block("build")
    marked.provenance["training_allowed"] = False
    assert sides(marked) == [], "a block a caller marked by hand stays out"


def test_held_out_grades_are_excluded_before_weighting_and_benchmark_grades_are_not(tmp_path):
    """Intention: a held-out grade cannot steer training weights; a benchmark grade does."""
    for how, kept in (("held-out check", ["out-work"]), ("benchmark check", ["out-diag", "out-work"])):
        diagnostic, ordinary = _block(block_id="out-diag"), _block(block_id="out-work")
        ingestor = object.__new__(TrainingBlockIngestor)
        ingestor.kg_nodes = {"block:out-diag": {"details": diagnostic.as_dict()},
                             "block:out-work": {"details": ordinary.as_dict()}}
        ingestor.store = SimpleNamespace(current=lambda subject, how=how: [
            {"attr": "graded_by", "value": how if subject.endswith("diag") else "gate"},
            {"attr": "passed", "value": "True"}])
        rated = []
        ingestor.analyzer = SimpleNamespace(rate_and_weight=lambda block, **kw: rated.append(block.block_id))
        assert sorted(b.block_id for b in ingestor.pull_from_kg()) == kept, how
        assert sorted(rated) == kept, how


def test_a_held_out_grade_does_not_become_action_direction_but_a_benchmark_grade_does(monkeypatch):
    """Intention: the ruler's grade never updates action outcomes; a benchmark's does, like the gate's."""
    from warp2.train.outputs_web import OutputsWeb
    from warp2.store.action import answers
    calls = []
    monkeypatch.setattr(answers, "record", lambda *a, **kw: calls.append(a) or {"moved": True})
    web = object.__new__(OutputsWeb)
    web.procedural = object()
    assert web.action_outcome({"id": "diagnostic", "passed": True, "how": "held-out check"}, "build") is False
    assert calls == []
    assert web.action_outcome({"id": "bench", "passed": True, "how": "benchmark check"}, "build") is True
    assert web.action_outcome({"id": "work", "passed": True, "how": "gate"}, "build") is True
    assert len(calls) == 2


def test_a_fleet_trial_is_stored_and_trains():
    """Intention: a fleet trial is a thing that was done — kept, and a training side."""
    ingestor = object.__new__(TrainingBlockIngestor)
    records = []
    ingestor.record_block = lambda block: records.append(block) or block.block_id
    ingestor.ingest_fleet_trial("fixture", "benchmark", "logic", "passed", "", 1.0, "prompt", "answer")
    assert len(records) == 1
    assert "measurement_only" not in records[0].provenance
    assert sides(records[0]), "the trial is an example"
