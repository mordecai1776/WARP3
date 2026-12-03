# WARP3/warp2/train/tests/test_logic_and_math_train.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_logic_and_math_train.py
#  Used by   : pytest.
#  Uses      : warp2/train/training_blocks.py (ingest_logic, ingest_math),
#              warp2/train/dataset.py (GroundTruthSynthesizer._kg_block_examples),
#              warp2/store/store.py.
#  Description:
#    A proven logic or maths block reaches the training text, with its proof
#    as the response; an unproven one never does.
#  User intention (Andrew, 2026-10-08):
#    "Lets fix that logic thing it needs to train on logic."
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train.dataset import GroundTruthSynthesizer
from warp2.train.training_blocks import TrainingBlockIngestor

PROOF = "def prove_modus_ponens():\n    return True, 'held', 1.0\n"


def _examples(tmp_path, write):
    """Intention: write blocks the way the side steps do, then read them the way training does."""
    state = tmp_path / "state"
    state.mkdir()
    store = Store(state / "store.db")
    write(TrainingBlockIngestor(state, store=store))
    return GroundTruthSynthesizer(tmp_path / "root", state, store=store)._kg_block_examples()


def test_a_proven_logic_proof_is_training_text(tmp_path):
    """Intention: the fix — logic blocks used to carry their proof only where training never looked."""
    got = _examples(tmp_path, lambda blocks: blocks.ingest_logic(
        concept="Modus ponens", domain="deductive", proof_name="Modus Ponens Prover",
        rule_or_proof=PROOF, test_msg="held", proven=True))
    assert [row["response"] for row in got] == [PROOF]


def test_an_unproven_logic_proof_is_never_copied(tmp_path):
    """Intention: a proof that did not hold is not something to learn to write."""
    got = _examples(tmp_path, lambda blocks: blocks.ingest_logic(
        concept="Modus ponens", domain="deductive", proof_name="Modus Ponens Prover",
        rule_or_proof=PROOF, test_msg="failed", proven=False))
    assert got == []


def test_a_proven_maths_proof_is_training_text(tmp_path):
    """Intention: maths goes the same way as logic."""
    got = _examples(tmp_path, lambda blocks: blocks.ingest_math(
        concept="Euclidean algorithm", domain="number_theory", proof_name="Euclid Prover",
        proof=PROOF, test_msg="held", proven=True))
    assert [row["response"] for row in got] == [PROOF]
