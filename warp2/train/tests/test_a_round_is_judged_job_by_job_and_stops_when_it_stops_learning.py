# WARP3/warp2/train/tests/test_a_round_is_judged_job_by_job_and_stops_when_it_stops_learning.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_a_round_is_judged_job_by_job_and_stops_when_it_stops_learning.py
#  Used by   : pytest.
#  Uses      : warp2/train/{paired,validation,runner,candidate_check,lora,
#              finetune}.py; a tiny model made here from a config.
#  Description:
#    The judge: two scorecards are compared over the jobs both did; a gain
#    clear of its own standard error is "better", a gain inside it is not,
#    and the same total reached on different jobs is told apart from the same
#    jobs. A round is promoted on that, whatever the two whole rates say.
#    The round: a square-root slice of the rows is held back by each row's
#    own hash; the loss on it is read as the round goes; the adapter is kept
#    at the lowest reading and the round ends at the first rise. A real tiny
#    round, end to end, holds rows back, reads them, and saves an adapter
#    that sits on every linear layer.
#  User intention (Andrew, 2026-11-09 21:46): "Yeah, let's get all that in
#    there." (BUILD_LOG 1488.)
# ============================================================================
from __future__ import annotations

import json

import pytest

from warp2.train.paired import job_scores, jobs_needed, paired
from warp2.train.validation import BestSoFar, check_every, held_back


def _card(gate, test):
    """Intention: a scorecard with held-out jobs scored as given."""
    return {"results": [{"task_id": "f1", "gate_passed": True}],
            "held_out": {"results": [{"task_id": f"h{i}", "gate_passed": g, "test_passed": t}
                                     for i, (g, t) in enumerate(zip(gate, test))]}}


def test_a_gain_clear_of_its_own_error_is_better_and_one_inside_it_is_not():
    """Intention: 12 of 20 jobs gained a point and none lost: better. One gained, one lost: not."""
    old = _card([False] * 20, [False] * 20)
    clear = paired(_card([True] * 12 + [False] * 8, [False] * 20), old)
    assert clear["jobs"] == 21 and clear["better"] and clear["wins"] == 12 and clear["losses"] == 0
    mixed = paired(_card([True] + [False] * 19, [False] * 20), _card([False, True] + [False] * 18, [False] * 20))
    assert mixed["mean"] == 0.0 and not mixed["better"] and mixed["wins"] == 1 and mixed["losses"] == 1
    assert paired(_card([True], [True]), {}) == {} and job_scores(_card([True], [True]))["held:h0"] == 2.0
    assert jobs_needed(mixed, mixed["se"]) == mixed["jobs"] and jobs_needed(mixed, mixed["se"] / 2) > mixed["jobs"]


def _runner(tmp_path):
    """Intention: a training runner with only a state folder."""
    from warp2.train.runner import TrainingRunner
    return TrainingRunner(tmp_path / "state")


def test_a_round_is_promoted_on_its_job_by_job_gain(tmp_path):
    """Intention: a higher rate that is inside its error is not promoted; a gain clear of it is; with no paired
    reading the old rule stands."""
    runner = _runner(tmp_path)
    done = {"status": "completed", "adapter_path": "a"}

    def prove_with(found, rate=0.6, replaced=0.5):
        return lambda base, adapter="", against=None, rival="": {
            "pass_rate": rate, "passed_tasks": 6, "total_tasks": 10, "against": replaced, "paired": found}
    noise = {"jobs": 30, "mean": 0.03, "se": 0.08, "better": False, "wins": 4, "losses": 3, "rival": "base"}
    promotion, shown = runner.graduated("m", 0.5, done, prove_with(noise))
    assert promotion == "not_promoted" and "not clear of chance" in shown["why"]
    assert shown["jobs_to_tell"] > noise["jobs"] and f"about {shown['jobs_to_tell']} jobs" in shown["why"]
    real = {"jobs": 30, "mean": 0.2, "se": 0.08, "better": True, "wins": 8, "losses": 2, "rival": "base"}
    promotion, shown = runner.graduated("m", 0.5, done, prove_with(real, rate=0.5, replaced=0.5))
    assert promotion == "promoted" and shown["paired"]["mean"] == 0.2
    promotion, _ = runner.graduated("m", 0.5, done, prove_with({}))
    assert promotion == "promoted"


def test_the_check_compares_with_what_the_round_would_replace(tmp_path, monkeypatch):
    """Intention: against the carried adapter when there is one, else the base - from kept cards."""
    from warp2.train.candidate_check import CandidateCheck
    check = CandidateCheck(tmp_path)
    cards = {"new": _card([True] * 10, [True] * 10), "old": _card([False] * 10, [False] * 10)}
    monkeypatch.setattr(check, "measured", lambda base, adapter: dict(cards[adapter], pass_rate=0.9))
    monkeypatch.setattr(check, "base", lambda base: dict(cards["new"], pass_rate=0.9))
    against_carry = check("m", "new", against=0.1, rival="old")
    assert against_carry["paired"]["rival"] == "old" and against_carry["better"]
    against_base = check("m", "new")
    assert against_base["paired"]["rival"] == "base" and not against_base["better"]


def test_a_square_root_slice_is_held_back_by_each_rows_own_hash():
    """Intention: 100 rows hold 10 back, the same 10 in any order; under four rows hold none."""
    rows = [{"instruction": f"q{i}", "response": f"a{i}"} for i in range(100)]
    taught, held = held_back(rows)
    assert len(held) == 10 and len(taught) == 90
    again_taught, again_held = held_back(list(reversed(rows)))
    assert {r["instruction"] for r in again_held} == {r["instruction"] for r in held}
    assert held_back(rows[:3]) == (rows[:3], []) and check_every(10) >= 10


def test_the_best_is_kept_and_the_first_rise_ends_the_round():
    """Intention: 1.0, 0.8 keep; 0.8 again neither; 0.9 stops; an unread loss says nothing."""
    watch = BestSoFar()
    assert [watch.read(x) for x in (1.0, 0.8, 0.8, None, 0.9)] == ["keep", "keep", "", "", "stop"]
    assert watch.best == 0.8 and watch.readings == [1.0, 0.8, 0.8, 0.9]


def test_a_real_tiny_round_holds_rows_back_and_keeps_an_adapter_on_every_linear_layer(tmp_path, monkeypatch):
    """Intention: end to end on a tiny model: rows held back and read, an adapter saved, on all linear layers."""
    pytest.importorskip("peft")
    transformers = pytest.importorskip("transformers")
    from tokenizers import Tokenizer, models, pre_tokenizers
    from warp2.train.finetune import LoRATrainer
    words = ["<pad>", "<eos>", "<unk>"] + [f"w{i}" for i in range(40)]
    raw = Tokenizer(models.WordLevel({w: i for i, w in enumerate(words)}, unk_token="<unk>"))
    raw.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tok = transformers.PreTrainedTokenizerFast(tokenizer_object=raw, pad_token="<pad>", eos_token="<eos>",
                                               unk_token="<unk>")
    folder = tmp_path / "tiny"
    transformers.LlamaForCausalLM(transformers.LlamaConfig(
        vocab_size=len(words), hidden_size=32, intermediate_size=64, num_hidden_layers=2, num_attention_heads=2,
        num_key_value_heads=2, max_position_embeddings=128, pad_token_id=0, eos_token_id=1,
        bos_token_id=1)).save_pretrained(folder)
    tok.save_pretrained(folder)
    data = tmp_path / "train.jsonl"
    data.write_text("\n".join(json.dumps({"instruction": f"w{i} w{i + 1}", "response": f"w{i + 2} w{i + 3}"})
                              for i in range(30)), encoding="utf-8")
    trainer = LoRATrainer(tmp_path / "state", "tiny")
    monkeypatch.setattr(trainer, "_find_model_path", lambda: folder)
    result = trainer.train_epoch(data, epochs=2, max_length=64)
    assert result["status"] == "completed", result
    metrics = result["metrics"]
    assert metrics["held_back_rows"] == 5 and metrics["eval_readings"] and metrics["best_eval_loss"] is not None
    config = json.loads((__import__("pathlib").Path(result["adapter_path"]) / "adapter_config.json").read_text())
    targets = {str(name).rsplit(".", 1)[-1] for name in config["target_modules"]}
    assert {"q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"} <= targets
    print(f"\n  [OK] 25 rows taught, 5 held back; held-back loss read {len(metrics['eval_readings'])} times, "
          f"best {metrics['best_eval_loss']}; adapters on {len(targets)} kinds of layer")
