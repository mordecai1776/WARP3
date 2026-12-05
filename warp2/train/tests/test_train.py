# WARP3/warp2/train/tests/test_train.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_train.py
#  Used by   : pytest
#  Uses      : warp2.train.*
#  Description:
#    Verification suite for LoRA persistence, checkpoint manager rotations,
#    practice project generation, skill datasets, and harvest gate enforcement.
#  User intention (Andrew):
#    Prove all training persistence, checkpoint, and practice generation behaviors.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.train import (
    CheckpointManager,
    TrainingRunner,
    cookbook_skill_spec,
    generate_project_from_failure,
    inject_lora,
    net_token_skill_spec,
    prepare_skill_dataset,
    validate_project_spec,
)


def test_practice_projects_generation():
    spec = generate_project_from_failure(
        task_name="render_graph",
        failure_reason="RecursionError on deep nested tags",
        broken_snippet="def render(t): return render(t.child)",
        target_area="graph_ui",
    )
    assert spec["kind"] == "practice_project"
    assert "render_graph" in spec["name"]

    val = validate_project_spec(spec)
    assert val["valid"] is True
    assert not val["errors"]

    invalid_spec = {"name": "test"}
    val_inv = validate_project_spec(invalid_spec)
    assert val_inv["valid"] is False


def test_skills_dataset_preparation(tmp_path: Path):
    examples = [{"input": f"ctx {i}", "output": f"tok {i}"} for i in range(10)]
    manifest = prepare_skill_dataset(tmp_path / "datasets", "net_tokens", examples, split_ratio=0.8)

    assert manifest["total_examples"] == 10
    assert manifest["train_count"] == 8
    assert manifest["test_count"] == 2
    assert (tmp_path / "datasets" / "net_tokens" / "train.jsonl").is_file()
    assert (tmp_path / "datasets" / "net_tokens" / "test.jsonl").is_file()

    spec_net = net_token_skill_spec()
    assert spec_net["skill_name"] == "net_tokens"
    # The name is the one the record uses. `cookbook_idioms` existed only in
    # a hand-written dict here; the live proofs, the tag network and the skill
    # bible all say `cookbook`, and one of the two had to give way.
    spec_cook = cookbook_skill_spec()
    assert spec_cook["skill_name"] == "cookbook"
    assert spec_cook["described"] is True
    assert spec_net["described"] is True


def test_training_runner_gating(tmp_path: Path):
    # Dummy store with 0 proven examples -> harvest gate must refuse
    class EmptyStore:
        def current(self, attr: str):
            return []

    runner = TrainingRunner(tmp_path / "state", store=EmptyStore())
    plan = runner.plan_training("net_tokens")
    assert plan["gate_passed"] is False
    assert "NOT ENOUGH TO LEARN FROM" in plan["gate_verdict"]

    res = runner.run_training("net_tokens")
    assert res["status"] == "refused"
    assert "Harvest gate refused" in res["reason"]

    # Forced run for isolated unit verification
    forced_res = runner.run_training("net_tokens", force_unverified=True)
    assert forced_res["status"] == "refused"
    assert not (tmp_path / "state" / "adapters").exists()
    assert not (tmp_path / "state" / "checkpoints").exists()


def test_ground_truth_synthesizer(tmp_path: Path):
    from warp2.train import GroundTruthSynthesizer
    proj_dir = tmp_path / "projects" / "math_proj" / "tests"
    proj_dir.mkdir(parents=True)
    (proj_dir / "test_math.py").write_text("def test_add(): assert 1 + 1 == 2\n", encoding="utf-8")

    synth = GroundTruthSynthesizer(root=tmp_path, state_dir=tmp_path / "state")
    extracted = synth.extract_examples()
    assert len(extracted) >= 1
    kinds = {ex["kind"] for ex in extracted}
    assert "test" in kinds or "repair" in kinds

    res = synth.build_datasets()
    assert res["total_extracted"] >= 1
    assert (tmp_path / "state" / "datasets" / "gate_compliance" / "train.jsonl").is_file()


def test_lora_trainer(tmp_path: Path, monkeypatch):
    from warp2.train import LoRATrainer
    dpath = tmp_path / "datasets" / "gate_compliance"
    dpath.mkdir(parents=True)
    (dpath / "train.jsonl").write_text('{"instruction": "test", "response": "pass"}\n', encoding="utf-8")

    trainer = LoRATrainer(state_dir=tmp_path / "state", model_name="test_model")
    monkeypatch.setattr(trainer, "_find_model_path", lambda: None)
    res = trainer.train_epoch(dataset_path=dpath, epochs=2)
    assert res["status"] == "refused"
    assert "metrics" not in res
    assert not (tmp_path / "state" / "checkpoints").exists()


def test_benchmark_evaluator(tmp_path: Path):
    from warp2.train import BenchmarkEvaluator

    class MockFleet:
        def roster(self):
            return ["mock_model"]

        def names(self):
            return ["mock_model"]

        def ask(self, model_name: str, prompt: str) -> str:
            return "```python\n# path: projects/benchmark_math/tests/test_math.py\ndef test_ratio():\n    assert 5.0 == 5.0\n```"

    evaluator = BenchmarkEvaluator(fleet=MockFleet(), state_dir=tmp_path / "state")
    scorecard = evaluator.evaluate_model("mock_model")
    assert scorecard["model"] == "mock_model"
    assert scorecard["total_tasks"] == 3
    assert scorecard["syntax_valid_rate"] > 0
    assert (tmp_path / "state" / "evaluations").is_dir()


def test_benchmark_requires_every_file_to_be_accepted(tmp_path):
    from warp2.train import BenchmarkEvaluator

    class Fleet:
        def ask(self, name, prompt):
            return ('```python\n# path: good.py\nx = 1\n```\n'
                    '```python\n# path: bad.py\nx = 2\n```')

    class Gate:
        def judge(self, action):
            accepted = action['target'] == 'good.py'
            return {'decided': True, 'accepted': accepted,
                    'issues': [] if accepted else ['rejected']}

    evaluator = BenchmarkEvaluator(Fleet(), Gate(), tmp_path)
    task = {'id': 'acceptance', 'kind': 'build', 'target': 'good.py'}
    result = evaluator.evaluate_model('model', [task])
    assert result['passed_tasks'] == 0
    assert result['syntax_valid_rate'] == 1.0
    evaluator.fleet.ask = lambda *args: '```python\n# path: good.py\nx = 1\n```'
    result = evaluator.evaluate_model('model', [task])
    assert result['passed_tasks'] == 1


def test_training_ready_harvest_cannot_license_unbound_dataset(tmp_path, monkeypatch):
    runner = TrainingRunner(tmp_path)
    monkeypatch.setattr(runner, 'check_gate', lambda: {'enough': True})
    result = runner.run_training('skill')
    assert result['status'] == 'refused'
    assert 'dataset binding' in result['reason']
    assert not list(tmp_path.iterdir())


def test_refused_work_does_not_become_invented_training_success(tmp_path):
    from warp2.train import GroundTruthSynthesizer
    import json
    journals = tmp_path / 'state' / 'journals'
    journals.mkdir(parents=True)
    (journals / 'run.jsonl').write_text(json.dumps({
        'verb': 'write_file', 'outcome': 'refused', 'target': 'bad.py'
    }) + '\n', encoding='utf-8')
    synth = GroundTruthSynthesizer(tmp_path, tmp_path / 'state')
    assert synth.extract_examples() == []
    result = synth.build_datasets()
    assert result['training_ready'] is False
    assert result['verification'] == 'unverified'


def test_finetuning_dependency_failure_is_not_simulated_success(tmp_path, monkeypatch):
    import sys
    from warp2.train import LoRATrainer
    dataset = tmp_path / 'train.jsonl'
    dataset.write_text('{"instruction":"x", "response":"y"}\n', encoding='utf-8')
    trainer = LoRATrainer(tmp_path / 'state', 'test_model')
    monkeypatch.setattr(trainer, '_find_model_path', lambda: tmp_path)
    monkeypatch.setitem(sys.modules, 'torch', None)
    result = trainer.train_epoch(dataset)
    assert result['status'] == 'error'
    assert 'metrics' not in result
    assert not (tmp_path / 'state' / 'checkpoints').exists()


def test_training_export_rechecks_both_files_and_keeps_real_prompt(tmp_path):
    from warp2.store.store import Store
    from warp2.train import GroundTruthSynthesizer
    from warp2.util import sha256_hex
    root = tmp_path / 'tree'
    root.mkdir()
    artifact = root / 'thing.py'
    test = root / 'test_thing.py'
    artifact.write_text('def f(): return 1\n', encoding='utf-8')
    test.write_text('from thing import f\ndef test_f(): assert f() == 1\n', encoding='utf-8')
    store = Store(tmp_path / 'state')
    store.assert_fact('thing.py', 'has', attr='verified_by', value='test_thing.py')
    digest = sha256_hex(artifact.read_bytes()) + ':' + sha256_hex(test.read_bytes())
    store.assert_fact('thing.py', 'has', attr='verified_bytes', value=digest)
    store.assert_fact('thing.py', 'has', attr='asked_for', value='Write a behavioral test of f returning 1')
    synth = GroundTruthSynthesizer(root, tmp_path / 'state', store=store)
    rows = synth.extract_examples()
    # Intention: the test AND the code it proves, part by part (2026-09-23). The tag form is no longer taught to
    # the language models beside them (BUILD_LOG 2649; Andrew 2026-12-04: the dehydrated form is for the Eye).
    assert [row['kind'] for row in rows][:2] == ['test', 'part']
    assert not any(row['kind'] == 'tag_form' for row in rows)
    assert rows[0]['verification'] == 'hash_bound' == rows[1]['verification']
    assert rows[0]['response'] == test.read_bytes().decode('utf-8')
    assert rows[1]['response'] == '# path: thing.py\ndef f(): return 1\n'
    assert rows[1]['verified_bytes'] == digest
    artifact.write_text('def f(): return 2\n', encoding='utf-8')
    assert synth.extract_examples() == []
    store.close()


def test_single_example_never_leaks_into_evaluation(tmp_path):
    manifest = prepare_skill_dataset(tmp_path, 'one', [{'instruction':'a','response':'b'}])
    assert manifest['train_count'] == 1
    assert manifest['test_count'] == 0


def test_real_small_model_training_saves_reloadable_adapter(tmp_path, monkeypatch):
    import pytest
    torch = pytest.importorskip('torch')
    pytest.importorskip('peft')
    from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace
    from peft import PeftModel
    from warp2.train import LoRATrainer
    # No downloads: a tiny local model exercises actual gradients and persistence.
    monkeypatch.setattr(torch.cuda, 'is_available', lambda: False)
    base = tmp_path / 'base'
    base.mkdir()
    model = GPT2LMHeadModel(GPT2Config(vocab_size=16, n_positions=128,
        n_embd=16, n_layer=1, n_head=2, bos_token_id=1, eos_token_id=2))
    model.save_pretrained(base)
    tokenizer = Tokenizer(WordLevel({'[UNK]':0, '[BOS]':1, '[EOS]':2,
        'user':3, 'assistant':4, 'one':5, 'two':6, 'answer':7}, unk_token='[UNK]'))
    tokenizer.pre_tokenizer = Whitespace()
    PreTrainedTokenizerFast(tokenizer_object=tokenizer, unk_token='[UNK]',
        bos_token='[BOS]', eos_token='[EOS]', pad_token='[EOS]').save_pretrained(base)
    data = tmp_path / 'data'
    data.mkdir()
    (data / 'train.jsonl').write_text('{"instruction":"one", "response":"two"}\n', encoding='utf-8')
    trainer = LoRATrainer(tmp_path / 'state', 'tiny')
    monkeypatch.setattr(trainer, '_find_model_path', lambda: base)
    result = trainer.train_epoch(data, epochs=1, max_steps=1, rank=2)
    assert result['status'] == 'completed', result
    assert Path(result['adapter_path']) != Path(result['checkpoint']['path'])
    assert (Path(result['checkpoint']['path']) / 'checkpoint.json').is_file()
    loaded = PeftModel.from_pretrained(GPT2LMHeadModel.from_pretrained(base), result['adapter_path'])
    trained = [tensor for name, tensor in loaded.state_dict().items() if 'lora_B' in name]
    assert trained and any(torch.count_nonzero(tensor).item() for tensor in trained)
    assert result['metrics']['real_training'] is True


def test_model_graduation_promotes_to_roster_and_fleet(tmp_path, monkeypatch):
    import json
    from warp2.store.store import Store
    from warp2.train import TrainingRunner
    from warp2.models.roster import assemble, write_roster
    from warp2.store.tagnet import TagNet

    root = tmp_path / "workspace"
    root.mkdir()
    state_dir = root / "state"
    state_dir.mkdir()

    store = Store(state_dir)
    store.assert_fact("warp2:root", "has", attr="path", value=str(root))

    models = [
        {
            "name": "qwen3-1.7b",
            "how": "direct",
            "path": str(root / "weights"),
            "enabled": False,
            "disabled_reason": "Waiting for training",
            "trainable": True,
            "kinds": ["build", "test"]
        }
    ]
    write_roster(root / "models.json", models)

    tagnet = TagNet(store)
    init_rep = assemble(root, tagnet)
    assert "qwen3-1.7b" not in init_rep["models"]
    assert any(s["entry"] == "qwen3-1.7b" for s in init_rep["skipped"])

    runner = TrainingRunner(state_dir, store=store)

    monkeypatch.setattr(runner, "check_gate", lambda: {"enough": True, "verdict": "VERIFIED_PASS", "positive_cases": 5})
    mock_examples = [
        {"kind": "build", "instruction": f"f{i}", "response": f"r{i}", "verification": "hash_bound"}
        for i in range(10)
    ]
    monkeypatch.setattr(runner, "_examples", lambda: (mock_examples, ""))

    ckpt = state_dir / "checkpoints" / "qwen3-1.7b" / "checkpoint-0001"
    ckpt.mkdir(parents=True)
    adapter = ckpt.parent / "adapter-123"
    adapter.mkdir()
    mock_payload = {
        "status": "completed",
        "checkpoint": {"path": str(ckpt)},
        "adapter_path": str(adapter),
        "metrics": {"final_train_loss": 0.05, "eval_loss": 0.06, "real_training": True}
    }
    monkeypatch.setattr(
        "warp2.record.children.run_watched",
        lambda *args, **kwargs: {
            "code": 0,
            "how": "exited",
            "said": f"WARP2_TRAIN={json.dumps(mock_payload)}\n"
        }
    )

    # Graduation now requires a benchmark, even when the data gate is bypassed.
    # Intention (BUILD_LOG 2649): the check also says what the round would replace did on the same jobs ("against"),
    # as the real check does; since the best-so-far rule (build log 327) a round with nothing to beat is not promoted,
    # and this test had failed since then for want of it.
    result = runner.run_training("gate_compliance", force_unverified=True,
                                 prove=lambda model: {"pass_rate": 1.0, "against": 0.4,  # fault: ok a test's own made-up rates
                                                      "passed_tasks": 5, "total_tasks": 5})
    assert result["status"] == "completed"
    assert result["promotion"] == "promoted"
    assert result["adapter_path"] == str(adapter)
    assert result["checkpoint_path"] == str(ckpt)
    from warp2.train.cycle import Cycle
    assert Cycle(store).start_from("gate_compliance", "qwen3-1.7b")["carry_from"] == str(adapter)
    assert store.current(subject="model:qwen3-1.7b", attr="adapter_path")[0]["value"] == str(adapter)

    status_facts = store.current(subject="model:qwen3-1.7b", attr="status")
    assert any(f["value"] == "graduated" for f in status_facts)
    supports_facts = store.current(subject="model:qwen3-1.7b", relation="supports")
    values = {f["object"] for f in supports_facts}
    assert "skill:gate_compliance" in values
    assert "capability:local_inference" in values

    roster_data = json.loads((root / "models.json").read_text(encoding="utf-8"))
    promoted_m = [m for m in roster_data["models"] if m["name"] == "qwen3-1.7b"][0]
    assert promoted_m["enabled"] is True
    assert promoted_m["adapter_path"] == str(adapter)
    assert promoted_m["status"] == "graduated"
    assert "disabled_reason" not in promoted_m

    fleet_rep = assemble(root, tagnet)
    assert "qwen3-1.7b" in fleet_rep["models"]
    store.close()


def test_the_training_bound_is_derived_and_kept(tmp_path):
    """TRAINING IS NOT BOUNDED BY A CLOCK SOMEBODY PICKED.

    Intention: this was `TRAIN_SECONDS = 600`, a fixed timeout in a tree whose
    deadline file opens with "No fixed timeouts". Andrew: training is the thing
    that takes the longest, and what it learns has to hold across changes. So
    the total comes from `Deadlines` — which learns what training costs and
    keeps it in `state/deadlines.json`, durable state that outlives a code
    change.
    """
    from warp2.record.deadline import Deadlines
    from warp2.record.supervisor import MASTER_SECONDS
    from warp2.train.runner import TrainingRunner

    keeper = Deadlines(tmp_path / "deadlines.json")
    runner = TrainingRunner(tmp_path, deadlines=keeper)

    # Intention: THE SAME OUTER EDGE AS EVERYTHING ELSE, and not a prediction
    # about training. What ends a frozen trainer is its silence; this is only
    # for one that keeps talking and never finishes.
    assert runner._bound() == float(MASTER_SECONDS)

    # And what it cost is still measured, which is what cadence reads.
    for _ in range(4):
        keeper.observe("train", 1800.0)
    assert keeper.cost("train")["basis"] == "measured"

    # And it is on disk, so the next run after a code change starts from it.
    keeper.save()
    assert Deadlines(tmp_path / "deadlines.json").cost("train")["basis"] == "measured"


def test_a_caller_that_owns_no_deadlines_never_writes_them(tmp_path):
    """Intention: one writer of the timing history. A person running a command
    gets the right bound to read and writes nothing, because a second writer on
    that file would overwrite the running loop's view of every other verb."""
    from warp2.record.deadline import Deadlines
    from warp2.train.runner import TrainingRunner

    keeper = Deadlines(tmp_path / "deadlines.json")
    for _ in range(4):
        keeper.observe("index_tree", 12.0)
    keeper.save()

    alone = TrainingRunner(tmp_path)
    assert alone._own is True
    assert alone._bound() > 0

    kept = Deadlines(tmp_path / "deadlines.json")
    assert kept.cost("index_tree")["basis"] == "measured", "another verb was lost"


def test_real_small_model_teaches_every_row_with_no_cap(tmp_path, monkeypatch):
    """Intention (check A2): with no cap set, every row is taught every epoch."""
    import json
    import pytest
    torch = pytest.importorskip('torch')
    pytest.importorskip('peft')
    from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace
    from warp2.train import LoRATrainer
    monkeypatch.setattr(torch.cuda, 'is_available', lambda: False)
    base = tmp_path / 'base'
    base.mkdir()
    GPT2LMHeadModel(GPT2Config(vocab_size=16, n_positions=128, n_embd=16, n_layer=1,
                               n_head=2, bos_token_id=1, eos_token_id=2)).save_pretrained(base)
    tokenizer = Tokenizer(WordLevel({'[UNK]':0, '[BOS]':1, '[EOS]':2,
        'user':3, 'assistant':4, 'one':5, 'two':6, 'answer':7}, unk_token='[UNK]'))
    tokenizer.pre_tokenizer = Whitespace()
    PreTrainedTokenizerFast(tokenizer_object=tokenizer, unk_token='[UNK]',
        bos_token='[BOS]', eos_token='[EOS]', pad_token='[EOS]').save_pretrained(base)
    data = tmp_path / 'data'
    data.mkdir()
    rows = [{"instruction": "one", "response": "two answer", "weight": 0.5 + i % 3} for i in range(57)]
    (data / 'train.jsonl').write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding='utf-8')
    trainer = LoRATrainer(tmp_path / 'state', 'tiny')
    monkeypatch.setattr(trainer, '_find_model_path', lambda: base)
    result = trainer.train_epoch(data, epochs=2, rank=2)
    assert result['status'] == 'completed', result
    steps = [json.loads(line) for path in (tmp_path / 'state').rglob('*.jsonl')
             for line in path.read_text(encoding='utf-8').splitlines()
             if '"step"' in line]
    taught = [s for s in steps if s.get('stage') == 'step']
    # Intention (BUILD_LOG 1488): the square-root slice held back to read the round on is not taught.
    from warp2.train.validation import held_back
    kept, held = held_back(rows)
    assert held and len(kept) + len(held) == 57
    assert len(taught) == len(kept) * 2
