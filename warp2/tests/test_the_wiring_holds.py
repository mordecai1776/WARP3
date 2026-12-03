# WARP3/warp2/tests/test_the_wiring_holds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_the_wiring_holds.py
#  Used by   : pytest.
#  Uses      : warp2/models/analysis.py, warp2/train/training_blocks.py,
#              warp2/ask/logic_learning.py, warp2/work/side/{images,shared}.py,
#              warp2/research/governor.py, warp2/run.py, warp2/store/store.py,
#              warp2/work/side/logic.py, warp2/work/loop.py (leases),
#              warp2/record/stamp.py (through run.py).
#  Description:
#    The wiring errors found on 2026-09-18, each held shut: a record read
#    under a name nobody writes, a write refused and swallowed, a value read
#    from a result that never carries it, and a door with no way to open it.
#  User intention (Andrew, 2026-09-18):
#    "go through and look for other wiring errors of this nature" — where a
#    record of how something went was meant to exist and did not.
# ============================================================================
from __future__ import annotations

from warp2 import run
from warp2.ask.logic_learning import PROOF_METHODS, TOPIC_PROOFS, LogicProver
from warp2.models.analysis import InflectionPoint, ModelAnalyzer
from warp2.store.store import Store, store_home
from warp2.train.training_blocks import TrainingBlockIngestor
from warp2.work.side.images import ImagesStep


def _store(tmp_path):
    return Store(tmp_path / "store", run="wiring", view_path=tmp_path / "view.sqlite3")


def test_an_inflection_is_traced_to_the_training_round_the_trainer_wrote(tmp_path):
    """Intention: analysis reads `training_round:*` — what warp2/train/runner.py writes."""
    store = _store(tmp_path)
    store.assert_fact("training_round:gate:1", "has", attr="round", value="1")
    store.assert_fact("training_round:gate:1", "has", attr="model", value="coder")
    store.assert_fact("training_round:gate:1", "has", attr="promotion", value="promoted")
    got = ModelAnalyzer(store=store).trace_to_training(
        InflectionPoint("coder", "9999-01-01T00:00:00+00:00", "pass", 0.1, 0.9))
    assert got["training_round"] == "training_round:gate:1"
    assert got["checkpoint"] == "promoted" and got["trained_model"] == "coder"


def test_a_training_block_reaches_the_kg_in_the_stores_own_words(tmp_path):
    """Intention: the block's properties are `has` facts; nothing is refused and hidden."""
    store = _store(tmp_path)
    ingestor = TrainingBlockIngestor(tmp_path, store=store)
    ingestor.ingest_visual(subject="red fox", status="approved", approved=True, rounds=1,
                           reader_score=1.0)
    assert ingestor.kg_errors == []
    assert [f["value"] for f in store.current(attr="subject")] == ["red fox"]
    assert store.current(attr="domain") and store.current(attr="modality")


def test_every_logic_proof_carries_its_own_code():
    """Intention: each name the prover gives has a method, and its code can be read."""
    names = {LogicProver.prove_logic_for(topic)[1] for topic in TOPIC_PROOFS}
    assert names == set(PROOF_METHODS)
    for name in names:
        assert LogicProver.proof_source(name).lstrip().startswith(("def ", "@"))


class _Ingestor:
    """Intention: keeps what the step handed over."""

    def __init__(self):
        self.got = {}

    def ingest_visual(self, **said):
        self.got = said


class _Shared:
    def __init__(self, tmp_path):
        self.loop = type("L", (), {"mistakes": None})()
        self.root, self.state, self.ingestor, self.last_subject = tmp_path, tmp_path, _Ingestor(), ""


def test_practice_is_weighed_by_what_the_readers_said(tmp_path, monkeypatch):
    """Intention: the readers' score and the picture go into the block, not a default."""
    import warp2.ask.visual as visual

    class _Visual:
        def __init__(self, *a):
            pass

        def practice(self, **kw):
            return {"subject": "fox", "status": "rejected", "approved": False, "rounds": 1,
                    "image_path": "img/fox.png", "evidence": {"score": 0.35}}

    monkeypatch.setattr(visual, "VisualLearning", _Visual)
    shared = _Shared(tmp_path)
    ImagesStep(shared).body()
    assert shared.ingestor.got["reader_score"] == 0.35
    assert shared.ingestor.got["reference_path"] == "img/fox.png"


def test_a_person_can_grant_research_as_proven(tmp_path):
    """Intention: the human verb has a command that reaches it."""
    state = tmp_path / "state"
    Store(store_home(state), run="seed").assert_fact("topic:x", "has", attr="kind", value="topic")
    assert run.main(["proven", "topic:x", "enough", "--root", str(tmp_path), "--state", str(state)]) == 0
    facts = Store(store_home(state), run="read").current(subject="topic:x", attr="research_status")
    assert facts and facts[0]["value"] == "generally_proven"


class _Journal:
    def __init__(self, entries):
        self.entries = entries

    def tail(self, count):
        return self.entries[-count:]


class _Stamps:
    def of(self):
        import os
        return {"code": "new", "model": "", "prompt": "", "clauses": "c", "policy": "", "pid": os.getpid()}


def test_a_run_says_what_changed_since_the_last_one():
    """Intention: `comparable` is asked before a run starts, and the changed fields are named."""
    before = {"code": "old", "model": "", "prompt": "", "clauses": "c", "policy": "", "pid": -1}
    machine = type("M", (), {})()
    machine.pathway = type("P", (), {"journal": _Journal([{"stamp": before}]), "stamps": _Stamps()})()
    assert run._say_what_changed_since(machine) == {"compared": True, "changed": ["code"]}
    machine.pathway.journal = _Journal([])
    assert run._say_what_changed_since(machine) == {"compared": False}


def test_model_work_takes_a_lease_and_gives_it_back(tmp_path):
    """Intention: heavy work leaves a record of who held the machine, and until when."""
    from warp2.work.tests.test_loop import _loop
    machine = _loop(tmp_path)
    machine.worker = lambda item, sliced: {"did": "tried"}
    report = machine.pass_once(index=True)
    assert "holds model_work" in report["lease"]
    assert machine.store.current(subject="lease:model_work", attr="holder")
    assert machine.store.current(subject="lease:model_work", attr="released_at")


def test_a_proven_logic_rule_becomes_logic_tags(tmp_path):
    """Intention: the Logic Web's first writer — part_of its domain, supported by its proof."""
    from warp2.work.side.logic import LogicStep
    store = _store(tmp_path)
    shared = type("S", (), {"loop": type("L", (), {"store": store})()})()
    stated = LogicStep(shared)._tag("Syllogism", "deduction", "Aristotelian Syllogism Engine", True)
    assert stated == 2
    assert store.current(subject="concept:Syllogism", attr="logic:part_of:domain:deduction")
    assert store.current(subject="proof:Aristotelian Syllogism Engine",
                         attr="logic:supports:concept:Syllogism")
    assert LogicStep(shared)._tag("x", "", "p", False) == 0


def test_the_old_warps_header_intentions_can_be_carried_by_hand(tmp_path):
    """Intention: the one-time carry has a command."""
    old = tmp_path / "old"
    old.mkdir()
    (old / "a.py").write_text("# User intention: keep it small\n#   and plain\nx = 1\n")
    state = tmp_path / "state"
    assert run.main(["carry", "intentions", str(old), "--root", str(tmp_path), "--state", str(state)]) == 0
    assert run.main(["carry", "nothing", "--root", str(tmp_path), "--state", str(state)]) == 2


def test_a_model_server_that_is_not_there_costs_the_work_nothing(tmp_path):
    """Intention: refused connection -> `reached` False -> the unit stays open, uncharged."""
    import socket

    from warp2.models.backends import Unreachable, http_model
    from warp2.work.tests.test_loop import _loop
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    try:
        http_model(f"http://127.0.0.1:{port}/v1/chat", "nobody", timeout=2)("hi")
        raise AssertionError("nothing is listening there")
    except Unreachable as exc:
        assert exc.reached is False
    machine = _loop(tmp_path)
    worker = object()
    absent = {"value": {"model": "qwen3:4b", "files": {}, "reached": False, "said": "not there"}}
    answered = {"value": {"model": "qwen3:4b", "files": {}, "said": "timed out"}}
    assert "left open" in machine.nobody_answered(worker, absent)
    assert machine.nobody_answered(worker, answered) == ""


def test_a_new_pathway_leaves_a_live_processs_step_alone(tmp_path):
    """Intention: the cockpit opening a pathway must not end the loop's running step."""
    from warp2.record.pathway import Pathway
    from warp2.record.receipts import Receipts
    from warp2.record.resume import this_process
    state = tmp_path / "state"
    first = Pathway(tmp_path, state, run_id="loop")
    first.receipts.intent("live", "train", "training:x", {"by": this_process()})
    first.receipts.intent("dead", "train", "training:y", {"by": {"pid": 999999, "started": "0"}})
    first.receipts.intent("old", "train", "training:z", {})
    Pathway(tmp_path, state, run_id="cockpit")
    left = {one["key"] for one in Receipts(state / "receipts" / "receipts.jsonl").unconfirmed()}
    assert left == {"live"}
