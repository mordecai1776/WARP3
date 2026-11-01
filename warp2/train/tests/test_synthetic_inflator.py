# WARP2/warp2/train/tests/test_synthetic_inflator.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_synthetic_inflator.py
#  Used by   : pytest
#  Uses      : warp2/store/webs.py, warp2/train/synthetic_inflator.py,
#              warp2/train/training_blocks.py, warp2/ui/snapshot.py
#  Description:
#    Unit tests verifying the Knowledge Graph Training Web and Synthetic Data
#    Inflation Engine.
#  User intention:
#    The same as the file it tests: see the header of warp2/store/webs.py and
#    warp2/train/synthetic_inflator.py.
# ============================================================================
from __future__ import annotations

import tempfile
from pathlib import Path
import pytest

from warp2.store.webs import WebFormer
from warp2.train.training_blocks import TrainingBlock, TrainingBlockIngestor
from warp2.train.synthetic_inflator import TrainingWebInflator
from warp2.ui.snapshot import ObserverSnapshot


@pytest.fixture
def temp_env():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "root"
        state = Path(td) / "state"
        root.mkdir(parents=True, exist_ok=True)
        state.mkdir(parents=True, exist_ok=True)
        yield root, state


def test_training_web_registered():
    """Verify 'training' web is registered in WebFormer with expected allowed relations."""
    former = WebFormer()
    training_web = former.get_web("training")
    assert training_web is not None
    assert training_web.name == "training"
    assert "trains" in training_web.allowed_types
    assert "anchored_to" in training_web.allowed_types
    assert "has_positive" in training_web.allowed_types
    assert "has_negative" in training_web.allowed_types
    assert "synthesizes_from" in training_web.allowed_types
    assert "boundary_of" in training_web.allowed_types


def test_training_block_synthetic_fields():
    """Verify TrainingBlock properly preserves synthetic properties through serialization."""
    block = TrainingBlock(
        block_id="tb_synth_001",
        domain="logic",
        subject="modus_ponens",
        intent="Learn valid detachment",
        positive={"rule": "modus_ponens"},
        negative={"fallacy": "affirming_the_consequent"},
        is_synthetic=True,
        synthetic_polarity="negative",
    )
    d = block.as_dict()
    assert d["is_synthetic"] is True
    assert d["synthetic_polarity"] == "negative"

    restored = TrainingBlock.from_dict(d)
    assert restored.is_synthetic is True
    assert restored.synthetic_polarity == "negative"
    assert restored.block_id == "tb_synth_001"


def test_boundary_coverage_analysis(temp_env):
    """Verify boundary coverage accurately tracks counts, ratios, and flags sparse needs."""
    root, state = temp_env
    ingestor = TrainingBlockIngestor(state_dir=state)

    # Only 1 positive logic block ingested
    ingestor.ingest_logic(
        concept="syllogism",
        domain="logic",
        proof_name="barbara",
        rule_or_proof="All M are P; All S are M",
        test_msg="verified",
        proven=True,
        time_ms=0.5,
    )

    coverage = ingestor.get_boundary_coverage(domain="logic")
    assert "logic" in coverage
    stats = coverage["logic"]
    assert stats["blocks"] == 1
    assert stats["positive_count"] == 1
    assert stats["negative_count"] == 0
    assert stats["needs_positive_inflation"] is True  # pos < 3
    assert stats["needs_negative_inflation"] is True  # neg < 2


def test_synthetic_inflator_positives_and_negatives(temp_env):
    """Verify TrainingWebInflator generates positive and negative synthetic blocks."""
    root, state = temp_env
    ingestor = TrainingBlockIngestor(state_dir=state)
    inflator = TrainingWebInflator(ingestor=ingestor, state_dir=state)

    # Inflate positives for logic
    pos_blocks = inflator.inflate_positives(domain="logic", concept="deduction", count=3)
    assert len(pos_blocks) == 3
    for b in pos_blocks:
        assert b.is_synthetic is True
        assert b.synthetic_polarity == "positive"
        assert b.domain == "logic"
        assert b.features.get("synthetic:positive") == 1.0

    # Inflate negatives for code (targeting off_by_one)
    neg_blocks = inflator.inflate_negatives(
        domain="code", concept="array_traversal", count=2, defect_type="off_by_one"
    )
    assert len(neg_blocks) == 2
    for b in neg_blocks:
        assert b.is_synthetic is True
        assert b.synthetic_polarity == "negative"
        assert b.domain == "code"
        assert b.features.get("synthetic:negative") == 1.0
        assert "off_by_one" in b.provenance.get("defect_type", "")


def test_balanced_boundary_inflation(temp_env):
    """Verify inflate_balanced_boundary creates symmetric (+1, -1) synthetic blocks."""
    root, state = temp_env
    inflator = TrainingWebInflator(state_dir=state)

    blocks = inflator.inflate_balanced_boundary(domain="game", concept="pacman_navigation", count=2)
    assert len(blocks) == 4  # 2 positive + 2 negative
    pos = [b for b in blocks if b.synthetic_polarity == "positive"]
    neg = [b for b in blocks if b.synthetic_polarity == "negative"]
    assert len(pos) == 2
    assert len(neg) == 2


def test_auto_inflate_sparse_domains(temp_env):
    """Verify auto_inflate_sparse_domains automatically balances depleted domains."""
    root, state = temp_env
    ingestor = TrainingBlockIngestor(state_dir=state)
    inflator = TrainingWebInflator(ingestor=ingestor, state_dir=state)

    # Ingest 1 visual block so the domain exists
    ingestor.ingest_visual(
        subject="cat_centering",
        status="approved",
        approved=True,
        rounds=1,
        reference_path="",
        reader_score=0.9,
    )

    report = inflator.auto_inflate_sparse_domains(threshold_pos=3, threshold_neg=2)
    assert "visual" in report["inflated"]
    assert report["inflated"]["visual"]["positives"] >= 2
    assert report["inflated"]["visual"]["negatives"] >= 2

    # Coverage should now be balanced
    cov = ingestor.get_boundary_coverage(domain="visual")
    assert cov["visual"]["positive_count"] >= 3
    assert cov["visual"]["negative_count"] >= 2
    assert cov["visual"]["needs_positive_inflation"] is False


def test_snapshot_includes_training_web(temp_env):
    """Verify ObserverSnapshot collects training blocks and Training Web KG nodes/edges."""
    root, state = temp_env
    ingestor = TrainingBlockIngestor(state_dir=state)
    inflator = TrainingWebInflator(ingestor=ingestor, state_dir=state)

    # Ingest a block and inflate a negative counterpart
    ingestor.ingest_logic(
        concept="de_morgan",
        domain="logic",
        proof_name="negation_rule",
        rule_or_proof="~(A & B) = ~A v ~B",
        test_msg="passed",
        proven=True,
        time_ms=0.3,
    )
    inflator.inflate_negatives(domain="logic", concept="de_morgan", count=1)

    snap = ObserverSnapshot(root, state).gather()
    assert "kg" in snap
    kg = snap["kg"]
    assert "training_blocks" in kg
    assert len(kg["training_blocks"]) >= 2

    # Nodes and edges in KG overgraph
    training_nodes = [n for n in kg["nodes"] if n.get("domain") == "training"]
    assert len(training_nodes) >= 1
    synth_blocks = [b for b in kg["training_blocks"] if b.get("is_synthetic")]
    assert len(synth_blocks) >= 1
