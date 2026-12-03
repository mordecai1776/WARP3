# WARP3/warp2/train/tests/test_kg_training_blocks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_kg_training_blocks.py
#  Used by   : pytest
#  Uses      : warp2/train/training_blocks.py, warp2/train/block_pairs.py,
#              projects/behemoth_eye/eye/warp_eye.py, warp2/train/dataset.py,
#              warp2/store/store.py.
#  Description:
#    Tests that all training systems (BlockPairs, WarpEye, GroundTruthSynthesizer)
#    pull weighted training blocks directly from the Knowledge Graph web and store.
#  User intention (Andrew, 2026-09-26):
#    "Everything should train from weighted training blocks with weighted training
#    blocks pulled from the kg."
# ============================================================================
from __future__ import annotations

from pathlib import Path
import pytest

from warp2.store.store import Store
from warp2.train.training_blocks import TrainingBlock, TrainingBlockIngestor
from warp2.train.block_pairs import BlockPairs
from warp2.train.dataset import GroundTruthSynthesizer
from projects.behemoth_eye.eye.warp_eye import EyeBook, WarpEye


@pytest.fixture
def test_env(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    state = tmp_path / "state"
    state.mkdir()
    store = Store(state / "store.db")
    return root, state, store


def test_pull_from_kg_with_dynamic_facts(test_env):
    """Verify TrainingBlockIngestor.pull_from_kg pulls from the KG web index and Store facts."""
    root, state, store = test_env
    ingestor = TrainingBlockIngestor(state, store=store)

    bid1 = ingestor.ingest_code(
        concept="binary_search",
        domain="code",
        recipe_name="bisect_left",
        code="def search(arr, x): return 0",
        test_msg="OK",
        proven=True,
        time_ms=1.5,
    )
    bid2 = ingestor.ingest_logic(
        concept="deduction",
        domain="logic",
        proof_name="modus_ponens",
        rule_or_proof="A, A->B |- B",
        test_msg="verified",
        proven=True,
    )

    # Assert dynamic store facts
    store.assert_fact(f"block:{bid1}", "has", attr="weight", value="2.5")
    store.assert_fact(f"block:{bid1}", "has", attr="score", value="0.99")

    # Pull all from KG
    blocks = ingestor.pull_from_kg(limit=10)
    assert len(blocks) >= 2
    b1 = next(b for b in blocks if b.block_id == bid1)
    # Dynamic Store facts modulate declared weight (2.5) blended with empirical score (0.99):
    # 2.5 * 0.5 + 0.99 * 0.5 = 1.745
    assert b1.weight == pytest.approx(1.745)

    # Pull by domain from KG
    code_blocks = ingestor.pull_from_kg(domain="code")
    assert any(b.block_id == bid1 for b in code_blocks)
    assert not any(b.block_id == bid2 for b in code_blocks)

    # Pull by concept
    concept_blocks = ingestor.pull_from_kg(concept="binary_search")
    assert concept_blocks[0].subject == "bisect_left"
    assert concept_blocks[0].positive.get("concept") == "binary_search"


def test_block_pairs_trains_from_kg_blocks(test_env):
    """Verify BlockPairs.train_step pulls weighted blocks directly from the KG."""
    root, state, store = test_env
    ingestor = TrainingBlockIngestor(state, store=store)

    bid = ingestor.ingest_game(
        game_name="Pong",
        won=True,
        steps=10,
        score=1.0,
        details="won rally",
        theme="arcade",
        correctness=1.0,
    )
    store.assert_fact(f"block:{bid}", "has", attr="weight", value="3.0")

    pairs = BlockPairs(state, ingestor)
    receipt = pairs.train_step(limit=1)
    assert receipt.blocks == 1
    assert "game" in receipt.domains

    book = EyeBook(state)
    assert "blocks: game" in book.tasks()
    WarpEye.forget(state)


def test_warp_eye_sync_from_kg_blocks(test_env):
    """Verify WarpEye.sync_from_kg_blocks pulls blocks from the KG into pending queues."""
    root, state, store = test_env
    ingestor = TrainingBlockIngestor(state, store=store)

    ingestor.ingest_code(
        concept="quicksort",
        domain="code",
        recipe_name="partition",
        code="def quicksort(): pass",
        test_msg="All tests passed",
        proven=True,
    )

    warp = WarpEye.for_state(state)
    synced = warp.sync_from_kg_blocks(ingestor=ingestor, limit=5)
    assert synced > 0

    assert "blocks: code" in warp.pending
    assert "everything: web" in warp.pending
    items = warp.pending["blocks: code"]
    assert len(items) >= 2  # positive and negative boundary

    # Run train_pending
    done = warp.train_pending(made=1, limit=1, seconds=0.01)
    assert isinstance(done, list)
    WarpEye.forget(state)


def test_ground_truth_synthesizer_pulls_kg_blocks(test_env):
    """Verify GroundTruthSynthesizer includes verified KG code/logic blocks."""
    root, state, store = test_env
    ingestor = TrainingBlockIngestor(state, store=store)

    ingestor.ingest_code(
        concept="heap_sort",
        domain="code",
        recipe_name="heapify",
        code="def heap_sort(arr): return sorted(arr)",
        test_msg="All assertions passed",
        proven=True,
    )

    synthesizer = GroundTruthSynthesizer(root, state, store=store)
    examples = synthesizer.extract_examples()
    kg_examples = [e for e in examples if e.get("verification") == "kg_block"]
    assert len(kg_examples) >= 1
    assert any("heap_sort" in e["instruction"] for e in kg_examples)
    assert any("def heap_sort" in e["response"] for e in kg_examples)
