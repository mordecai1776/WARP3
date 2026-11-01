# WARP2/warp2/train/tests/test_weighted_training.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_weighted_training.py
#  Used by   : pytest.
#  Uses      : warp2/train/finetune.py, warp2/train/skills.py,
#              warp2/train/runner.py, warp2/store/store.py.
#  Description:
#    That a weight survives the trip from the weighing to the trainer, and that
#    what a round was — its arm, its loss, what it taught — is written down.
#  User intention (Andrew, 2026-09-11):
#    "each thing should have its own weighting." A weight computed and then
#    dropped on the way to the dataset is a weighting that does nothing, which
#    is indistinguishable from not having built it.
# ============================================================================
from __future__ import annotations

import json

from warp2.store.store import Store
from warp2.train.finetune import weight_of
from warp2.train.runner import TrainingRunner
from warp2.train.skills import prepare_skill_dataset
from warp2.train.weights import TAUGHT


def example(name: str, weight=None) -> dict:
    one = {"instruction": f"write {name}", "response": f"# {name}",
           "kind": "test", "artifact": f"src/{name}.py", "test": f"t/{name}.py"}
    if weight is not None:
        one["weight"] = weight
    return one


def test_an_example_with_no_weight_counts_one():
    """Intention: an unweighted dataset trains exactly the way it always did,
    so the weighting is a thing that was added rather than a thing that has to
    be there."""
    assert weight_of({}) == 1.0
    assert weight_of({"instruction": "x"}) == 1.0
    assert weight_of(None) == 1.0


def test_a_weight_that_arrives_broken_cannot_wipe_out_a_run():
    """Intention: the dataset is written by one program and read by another.
    The weighing bounds what it writes; this bounds what is read, because a
    negative weight would train AWAY from a proven example and a huge one would
    make a round about a single file."""
    assert weight_of({"weight": "3"}) == 3.0
    assert weight_of({"weight": -9}) == 0.05
    assert weight_of({"weight": 10_000}) == 8.0
    assert weight_of({"weight": "not a number"}) == 1.0
    assert weight_of({"weight": float("nan")}) == 1.0


def test_the_weight_reaches_the_dataset_file(tmp_path):
    """THE TRIP THAT MATTERS.

    Intention: the weighing, the dataset writer and the trainer are three
    programs — the last one is a separate process. A weight that is computed
    and then dropped between them is a weighting that does nothing at all, and
    nothing would say so.
    """
    examples = [example("a", 2.5), example("b", 0.4), example("c", 1.0)]
    prepare_skill_dataset(tmp_path / "datasets", "gate_compliance", examples)
    written = (tmp_path / "datasets" / "gate_compliance" / "train.jsonl")
    rows = [json.loads(line) for line in
            written.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert rows
    assert all("weight" in row for row in rows)
    assert {weight_of(row) for row in rows} <= {2.5, 0.4, 1.0}


def test_a_round_is_written_down_whatever_happened_to_it(tmp_path):
    """Intention: a control arm that only records the rounds that finished is a
    control arm that compares the live arm's failures against nothing."""
    store = Store(tmp_path / "state")
    runner = TrainingRunner(tmp_path / "state", store=store)
    said = runner.note_round("gate_compliance", "qwen3-1.7b", 4,
                             {"arm": "control", "weights": [1.0, 1.0]},
                             [example("a"), example("b")],
                             final_loss=1.25, promotion="not_promoted",
                             task="src/a.py")
    assert said["arm"] == "control" and said["round"] == 4

    kept = {fact["attr"]: fact["value"]
            for fact in store.current(subject="training_round:gate_compliance:4")}
    assert kept["arm"] == "control"
    assert kept["loss"] == "1.25"
    assert kept["task"] == "src/a.py"
    assert kept["promotion"] == "not_promoted"


def test_the_round_number_carries_across_runs(tmp_path):
    """Intention: the arm is decided from the round, so a round number that
    restarted at one every time the loop restarted would put the same rounds in
    the same arm for ever."""
    store = Store(tmp_path / "state")
    runner = TrainingRunner(tmp_path / "state", store=store)
    assert runner.rounds_so_far("gate_compliance") == 0
    runner.note_round("gate_compliance", "m", 1, {"arm": "live", "weights": []},
                      [], final_loss=None, promotion="not_promoted")
    assert runner.rounds_so_far("gate_compliance") == 1
    assert TrainingRunner(tmp_path / "state", store=store).rounds_so_far(
        "gate_compliance") == 1


def test_every_example_remembers_it_was_taught(tmp_path):
    """Intention: this is what the weighing's fourth reading looks at. An
    example that has been in every round so far and has not fixed the problem
    should stop pulling so hard — and it can only do that if somebody counted.
    """
    store = Store(tmp_path / "state")
    runner = TrainingRunner(tmp_path / "state", store=store)
    assert runner.note_taught([example("a"), example("b")]) == 4
    runner.note_taught([example("a")])
    assert store.current(subject="src/a.py", attr=TAUGHT)[0]["value"] == "2"
    assert store.current(subject="src/b.py", attr=TAUGHT)[0]["value"] == "1"


def test_teaching_is_counted_off_the_examples_and_not_off_the_weights(tmp_path):
    """FOUND BEFORE IT BIT.

    Intention: `Weighing.over` hands back what each example is worth and the
    readings behind it — it does not hand back the example. Counting teaching
    off that list would count nothing at all, silently, for ever, and the
    fourth reading would be a factor that is always exactly one.
    """
    store = Store(tmp_path / "state")
    runner = TrainingRunner(tmp_path / "state", store=store)
    weights_shaped = [{"weight": 1.0, "because": {}}, {"weight": 2.0, "because": {}}]
    assert runner.note_taught(weights_shaped) == 0
    assert runner.note_taught([example("a")]) == 2


def test_a_model_whose_weights_never_arrived_is_named_plainly():
    """MEASURED ON ANDREW'S RECORD, 2026-09-12: FOURTEEN RUNS, ZERO FINISHED.

    Intention: the first four died on "Function MmBackward0 returned an invalid
    gradient at index 1 - expected device meta but got cuda:0". `meta` means
    the weights were never read — transformers loads that way when accelerate
    is present, and `.to(device)` cannot bring a meta tensor back. LoRA was
    injected onto parameters that were not there and the whole thing surfaced
    deep in the backward pass, saying nothing about the real cause. Asking
    directly is the difference between a legible refusal and a riddle.
    """
    from warp2.train.finetune import on_meta

    class Ghost:
        class Where:
            type = "meta"
        device = Where()

    class Real:
        class Where:
            type = "cpu"
        device = Where()

    class Model:
        def __init__(self, params):
            self._params = params

        def named_parameters(self):
            return list(self._params)

    assert on_meta(Model([("a.weight", Ghost()), ("b.weight", Real())])) == ["a.weight"]
    assert on_meta(Model([("a.weight", Real())])) == []


def test_a_model_that_will_not_answer_is_not_called_a_ghost():
    """Intention: this runs on the way into a training run, and a check that
    raises would stop the very thing it is there to protect. A model that will
    not list its parameters is reported as having none missing, and the run
    goes on to fail honestly wherever it really fails."""
    from warp2.train.finetune import on_meta

    class Broken:
        def named_parameters(self):
            raise RuntimeError("this model does not answer that")

    assert on_meta(Broken()) == []


def test_a_killed_training_run_still_says_how_far_it_got(tmp_path):
    """FIFTEEN RUNS, AND NOT ONE STEP HAS EVER BEEN SEEN.

    Intention: the trainer prints a line per step, and every one goes into the
    child's output file, which the parent reads ONCE — when the child ends. A
    run killed at minute twenty-nine leaves nothing: no steps, no loss, no sign
    of how far it got. That is exactly what happened on 2026-09-12, when
    training ran for thirty minutes and the record holds not a word about it.
    Written and flushed line by line, the file is there whatever happens next.
    """
    import json as _json
    from warp2.train.finetune import Progress

    told = Progress(tmp_path)
    told.say("about_to", model="qwen3-1.7b", samples=61)
    told.say("step", epoch=1, step=1, loss=2.5)
    told.say("step", epoch=1, step=2, loss=2.1)
    # deliberately NOT closed — this is the killed case
    written = (tmp_path / "training" / "progress.jsonl").read_text(encoding="utf-8")
    lines = [_json.loads(one) for one in written.splitlines() if one.strip()]
    assert [one["stage"] for one in lines] == ["about_to", "step", "step"]
    assert lines[-1]["step"] == 2 and lines[-1]["loss"] == 2.1
    assert all(one["at"] for one in lines)
    told.close()


def test_a_progress_note_never_stops_a_training_run(tmp_path):
    """Intention: this exists to make a run legible, and a note that raised
    would stop the very thing it is there to watch. Unable to write, it says
    nothing and the run goes on."""
    from warp2.train.finetune import Progress

    # A file cannot serve as the state directory on either Windows or Linux.
    # /proc is only unwritable on Linux; on Windows it created a real C:\proc.
    blocked = tmp_path / "not-a-directory"
    blocked.write_text("occupied", encoding="utf-8")
    told = Progress(blocked)
    assert told.handle is None
    told.say("about_to", model="x")        # must not raise
    told.close()


def test_progress_carries_on_after_the_file_goes_away(tmp_path):
    """Intention: a state folder can be swept while a long run is going. One
    failed write turns the notes off; it does not turn the training off."""
    from warp2.train.finetune import Progress

    told = Progress(tmp_path)
    told.say("about_to", model="x")
    told.handle.close()                    # as a sweep or a full disk would
    told.say("step", epoch=1, step=1)      # must not raise
    assert told.handle is None
    told.close()


def test_a_model_graduates_only_when_it_does_the_work(tmp_path):
    """ANDREW, 2026-09-12: "It should only graduate when it can do the work."

    Intention: graduation asked one question — was the final TRAINING loss
    under 4.0. That is the loss on the very examples it was just fitted to,
    and 4.0 is a number almost anything clears. The run watched on 2026-09-12
    came in at 1.1976 and was promoted having never been asked to do a single
    job. What earns the roster now is doing jobs it was not trained on, judged
    by the same gate that judges everything else.
    """
    from warp2.train.runner import TrainingRunner

    runner = TrainingRunner(tmp_path)
    finished = {"status": "completed"}

    def did(passed, total):
        return lambda name: {"pass_rate": passed / total,
                             "passed_tasks": passed, "total_tasks": total}

    # Intention (2026-10-18, build log 327): the bar is what it replaces.
    how, why = runner.graduated("qwen3-1.7b", 1.1976, finished, did(3, 3), against=2 / 3)
    assert how == "promoted"
    assert "3 of 3" in why["why"]

    how, why = runner.graduated("qwen3-1.7b", 1.1976, finished, did(2, 3), against=2 / 3)
    assert how == "not_promoted", "a low training loss must not be enough, nor a tie"
    assert "2 of 3" in why["why"]

    how, why = runner.graduated("qwen3-1.7b", 1.1976, finished, did(0, 3), against=0.0)
    assert how == "not_promoted"


def test_the_best_so_far_is_promoted_without_a_fixed_bar(tmp_path):
    """Intention (Andrew, 2026-10-18, build log 327): "a schema where it just
    used the best ones that it had." Round 2 of gate_compliance did 28 of 53
    (0.53) against the 0.47 of what it would replace and was not promoted,
    because the bar was all of the benchmark. Fails on the old code."""
    from warp2.train.runner import TrainingRunner

    def card(passed, total, against):
        return lambda name, adapter="", against=None, _a=against: {
            "pass_rate": passed / total, "passed_tasks": passed, "total_tasks": total,
            "against": _a, "better": passed / total > _a}

    runner = TrainingRunner(tmp_path)
    finished = {"status": "completed", "adapter_path": "a"}
    how, why = runner.graduated("m", 1.0, finished, card(28, 53, 0.4717), against=0.4717)
    assert how == "promoted", why
    how, why = runner.graduated("m", 1.0, finished, card(22, 53, 0.5283), against=0.5283)
    assert how == "not_promoted"
    how, why = runner.graduated("m", 1.0, finished, card(3, 3, None))
    assert how == "not_promoted", "with nothing to compare, it has not shown it is the best"


def test_nothing_to_check_with_is_a_no(tmp_path):
    """Intention: it would be easy to read "no prover" as "carry on as before",
    and that is exactly the reading that let sixteen rounds promote on a
    training loss. A model nobody could test has not shown anything."""
    from warp2.train.runner import TrainingRunner

    how, why = TrainingRunner(tmp_path).graduated(
        "qwen3-1.7b", 1.0, {"status": "completed"}, None)
    assert how == "not_promoted"
    assert "could check" in why["why"]


def test_a_run_that_diverged_is_not_even_tested(tmp_path):
    """Intention: loss stays as a PRECONDITION. A run that did not converge is
    not worth nine minutes of benchmark calls to confirm it."""
    from warp2.train.runner import TrainingRunner

    asked = []
    how, why = TrainingRunner(tmp_path).graduated(
        "m", 9.9, {"status": "completed"},
        lambda name: asked.append(name) or {"pass_rate": 1.0})
    assert how == "not_promoted"
    assert asked == [], "it must not spend the benchmark on a diverged run"
    assert "ceiling" in why["why"]


def test_a_broken_check_never_promotes_by_accident(tmp_path):
    """Intention: the models are local and the runner they answer on can be
    down. A benchmark that throws must read as "not shown", never as "fine"."""
    from warp2.train.runner import TrainingRunner

    def broken(name):
        raise RuntimeError("the local model runner is not answering")

    how, why = TrainingRunner(tmp_path).graduated(
        "m", 1.0, {"status": "completed"}, broken)
    assert how == "not_promoted"
    assert "could not be run" in why["why"]
