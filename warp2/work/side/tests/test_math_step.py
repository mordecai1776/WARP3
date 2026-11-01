# WARP2/warp2/work/side/tests/test_math_step.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_math_step.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py, warp2/work/side/{maths,logic,skill_work,
#              turns}.py, warp2/ask/{math,logic}_learning.py (web stubbed),
#              warp2/store/logic.py, warp2/train/training_blocks.py.
#  Description:
#    The maths step follows the logic step's rules: a topic with a proof is
#    proven and written as a training block with its code; a topic with none
#    becomes build work once and gets no block; and maths and logic never take
#    back each other's claims.
#  User intention (Andrew, 2026-10-08):
#    "we need to add in math in the same way as logic is in there."
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import pytest

from warp2.work.loop import Loop
from warp2.work.side.logic import LogicStep
from warp2.work.side.maths import MathStep
from warp2.work.side.skill_work import artifact_of


class _Blocks:
    """Intention: catches what would be written as training, instead of writing it."""

    def __init__(self) -> None:
        self.logic, self.math = [], []

    def ingest_logic(self, **row):
        self.logic.append(row)

    def ingest_math(self, **row):
        self.math.append(row)


@pytest.fixture
def machine(tmp_path):
    """Intention: a loop on a tiny tree; no step reaches the web."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: x.\ndef hold(n):\n    return n\n",
                                           encoding="utf-8")
    loop = Loop(root, tmp_path / "state", run_id="maths")
    yield loop
    loop.close()


def _step(cls, loop, topic, monkeypatch):
    """Intention: the real step, with the topic fixed and the thread and blocks caught."""
    import warp2.ask.logic_learning as logic
    import warp2.ask.math_learning as maths
    for learner in (logic.LogicLearning, maths.MathLearning):
        monkeypatch.setattr(learner, "search_online_concept", lambda self, t, timeout=4.0: None)
        monkeypatch.setattr(learner, "pick_next_concept_to_learn", lambda self: ("d", topic))
    shared = SimpleNamespace(loop=loop, root=loop.root, state=loop.state,
                             ingestor=_Blocks(), tell=lambda *a, **k: None)
    return cls(shared), shared.ingestor


def test_a_proven_topic_is_a_block_with_its_code(machine, monkeypatch):
    """Intention: proven by its own proof; the block carries that proof's code; the KG is told."""
    step, blocks = _step(MathStep, machine, "Sieve of Eratosthenes", monkeypatch)
    got = step()
    assert got["status"] == "proven" and got["proof"] == "Prime Sieve Verifier"
    assert blocks.math[-1]["proven"] is True and "def prove_prime_sieve" in blocks.math[-1]["proof"]
    assert machine.store.current(subject="proof:Prime Sieve Verifier",
                                 attr="logic:supports:concept:Sieve of Eratosthenes")


def test_a_topic_with_no_proof_is_built_not_called_proven(machine, monkeypatch):
    """Intention: Taylor series becomes maths build work once; no block, no "proven"."""
    step, blocks = _step(MathStep, machine, "Taylor series", monkeypatch)
    first, second = step(), step()
    assert first["status"] == "commissioned" and second["status"] == "being_built"
    assert blocks.math == []
    where = artifact_of("math", "Taylor series")
    assert where == "projects/skills/math/taylor_series.py"
    assert machine.store.current(subject=where, attr="user_intention")


def test_a_built_topic_is_proven_once_a_test_verifies_it(machine, monkeypatch):
    """Intention: on disk is a draft; verified_by makes it proven, and its code is the block."""
    step, blocks = _step(MathStep, machine, "Derivative", monkeypatch)
    step()
    where = artifact_of("math", "Derivative")
    (machine.root / where).parent.mkdir(parents=True, exist_ok=True)
    (machine.root / where).write_text("def derivative(f, x):\n    return 0\n", encoding="utf-8")
    assert step()["status"] == "being_built" and blocks.math == []
    machine.store.assert_fact(where, "has", attr="verified_by", value="test_derivative.py")
    got = step()
    assert got["status"] == "proven" and got["proof"] == where
    assert "def derivative" in blocks.math[-1]["proof"]


def test_maths_and_logic_leave_each_others_claims_alone(machine, monkeypatch):
    """Intention: each step takes back only its own unbacked claims."""
    from warp2.store.logic import LogicStore
    tags = LogicStore(machine.store)
    tags.attach("proof:Prime Sieve Verifier", "concept:Sieve of Eratosthenes", "supports", temp=1.0)
    tags.attach("proof:DPLL Boolean SAT Solver", "concept:Boolean satisfiability problem",
                "supports", temp=1.0)
    tags.attach("proof:Prime Sieve Verifier", "concept:Determinant", "supports", temp=1.0)
    logic_step, _ = _step(LogicStep, machine, "Modus tollens", monkeypatch)
    assert logic_step()["taken_back"] == 0
    math_step, _ = _step(MathStep, machine, "Taylor series", monkeypatch)
    assert math_step()["taken_back"] == 1
    left = {(t.source, t.target) for t in tags.all_tags() if t.type_name == "supports"}
    assert ("proof:Prime Sieve Verifier", "concept:Determinant") not in left
    assert ("proof:Prime Sieve Verifier", "concept:Sieve of Eratosthenes") in left
    assert ("proof:DPLL Boolean SAT Solver", "concept:Boolean satisfiability problem") in left


def test_the_maths_step_has_its_turn():
    """Intention: hooked into the one loop, right after logic."""
    from warp2.work.side.turns import ORDER
    assert ORDER.index(MathStep) == ORDER.index(LogicStep) + 1


def test_a_maths_block_reaches_the_training_text(tmp_path):
    """Intention: the block keeps the proof as code, under the maths domain, so the dataset can read it."""
    from warp2.train.training_blocks import TrainingBlockIngestor
    ingestor = TrainingBlockIngestor(tmp_path / "state")
    ingestor.ingest_math(concept="Euclidean algorithm", domain="number_theory",
                         proof_name="Euclidean GCD and Bezout Prover",
                         proof="def prove_euclid_gcd():\n    return True\n",
                         test_msg="held", proven=True, time_ms=1.0)
    blocks = [b for b in ingestor.load_blocks() if b.domain == "math"]
    assert blocks and "def prove_euclid_gcd" in blocks[0].positive["code"]
    assert blocks[0].modality == "logic"
