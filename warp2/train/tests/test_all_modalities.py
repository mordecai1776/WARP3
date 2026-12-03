# WARP3/warp2/train/tests/test_all_modalities.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_all_modalities.py
#  Used by   : pytest
#  Uses      : warp2/store/webs.py, warp2/train/synthetic_inflator.py,
#              warp2/train/training_blocks.py, warp2/ui/snapshot.py
#  Description:
#    Unit tests verifying data of all modalities across the Training Blocks,
#    Knowledge Graph Training Web, and Synthetic Data Inflation Engine.
#  User intention:
#    The same as the file it tests: see the header of warp2/store/webs.py and
#    warp2/train/synthetic_inflator.py.
# ============================================================================
from __future__ import annotations

import tempfile
from pathlib import Path
import pytest

from warp2.store.webs import WebFormer
from warp2.train.training_blocks import (
    ALL_MODALITIES,
    PotentialSpaceReducer,
    TrainingBlock,
    TrainingBlockIngestor,
    infer_modality_from_domain,
)
from warp2.train.synthetic_inflator import TrainingWebInflator, MODALITY_DEFECT_CATALOG
from warp2.ui.snapshot import ObserverSnapshot


@pytest.fixture
def temp_env():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "root"
        state = Path(td) / "state"
        root.mkdir(parents=True, exist_ok=True)
        state.mkdir(parents=True, exist_ok=True)
        yield root, state


def test_all_modalities_defined_and_inferred():
    """Verify ALL_MODALITIES constants and domain-to-modality inference."""
    assert "visual" in ALL_MODALITIES
    assert "video" in ALL_MODALITIES
    assert "spatial_3d" in ALL_MODALITIES
    assert "audio" in ALL_MODALITIES
    assert "action" in ALL_MODALITIES
    assert "code" in ALL_MODALITIES
    assert "logic" in ALL_MODALITIES
    assert "text" in ALL_MODALITIES
    assert "graph" in ALL_MODALITIES
    assert "multimodal" in ALL_MODALITIES

    assert infer_modality_from_domain("visual") == "visual"
    assert infer_modality_from_domain("video") == "video"
    assert infer_modality_from_domain("3d") == "spatial_3d"
    assert infer_modality_from_domain("holographic") == "spatial_3d"
    assert infer_modality_from_domain("audio") == "audio"
    assert infer_modality_from_domain("sound") == "audio"
    assert infer_modality_from_domain("game") == "action"
    assert infer_modality_from_domain("code") == "code"
    assert infer_modality_from_domain("logic") == "logic"
    assert infer_modality_from_domain("fleet") == "text"
    assert infer_modality_from_domain("knowledge") == "graph"


def test_training_block_modality_serialization():
    """Verify TrainingBlock preserves modality fields through serialization."""
    block = TrainingBlock(
        block_id="tb_audio_001",
        domain="audio",
        subject="reverb_tail",
        intent="Learn harmonic decay",
        positive={"sample_rate": 44100, "clarity": 0.95},
        negative={"defect": "clipping"},
        modality="audio",
        modalities=["audio"],
        modality_payload={"duration_sec": 2.5, "sample_rate": 44100},
    )
    d = block.as_dict()
    assert d["modality"] == "audio"
    assert d["modalities"] == ["audio"]
    assert d["modality_payload"]["sample_rate"] == 44100

    restored = TrainingBlock.from_dict(d)
    assert restored.modality == "audio"
    assert restored.modalities == ["audio"]
    assert restored.modality_payload["duration_sec"] == 2.5
    assert restored.potential_energy() > 0.0


def test_modality_boundary_coverage_and_filtering(temp_env):
    """Verify boundary coverage breaks down by modality and supports modality filtering."""
    root, state = temp_env
    ingestor = TrainingBlockIngestor(state_dir=state)

    ingestor.ingest_logic("modus ponens", "logic", "mp", "p, p->q |- q", "held", True, 1.0)
    ingestor.ingest_game("Snake", True, 12, 0.9, "ate 3", "cat", 1.0)

    cov = ingestor.get_boundary_coverage()
    assert "modality_coverage" in cov
    m_cov = cov["modality_coverage"]
    assert "logic" in m_cov
    assert "action" in m_cov
    assert m_cov["logic"]["blocks"] == 1
    assert m_cov["logic"]["needs_positive_inflation"] is True

    # Test filtering load_blocks by modality
    logic_blocks = ingestor.load_blocks(modality="logic")
    assert len(logic_blocks) == 1
    assert logic_blocks[0].modality == "logic"


def test_synthetic_inflation_by_modality(temp_env):
    """Verify TrainingWebInflator generates synthetic blocks for specific modalities."""
    root, state = temp_env
    ingestor = TrainingBlockIngestor(state_dir=state)
    inflator = TrainingWebInflator(ingestor=ingestor, state_dir=state)

    # Inflate audio blocks
    audio_blocks = inflator.inflate_by_modality("audio", concept="game_jump_sound", count=3, polarity="positive")
    assert len(audio_blocks) == 3
    for b in audio_blocks:
        assert b.modality == "audio"
        assert b.is_synthetic is True
        assert b.synthetic_polarity == "positive"
        assert b.features.get("modality:audio", 0.0) > 0.0
        assert "sample_rate" in b.modality_payload

    # Inflate 3D spatial near-miss defects
    spatial_neg = inflator.inflate_by_modality("spatial_3d", concept="procedural_dungeon_wall", count=2, polarity="negative")
    assert len(spatial_neg) == 2
    for b in spatial_neg:
        assert b.modality == "spatial_3d"
        assert b.is_synthetic is True
        assert b.synthetic_polarity == "negative"
        assert b.features.get("modality:spatial_3d", 0.0) > 0.0


def test_auto_inflate_sparse_modalities(temp_env):
    """Verify auto_inflate_sparse_domains detects and inflates depleted modalities."""
    root, state = temp_env
    ingestor = TrainingBlockIngestor(state_dir=state)
    inflator = TrainingWebInflator(ingestor=ingestor, state_dir=state)

    # Ingest 1 logic block so the logic modality is recognized as sparse
    ingestor.ingest_logic("modus ponens", "logic", "mp", "p, p->q |- q", "held", True, 1.0)

    report = inflator.auto_inflate_sparse_domains(threshold_pos=3, threshold_neg=2)
    assert "logic" in report["modality_inflated"]
    assert report["modality_inflated"]["logic"]["positives"] >= 2
    assert report["modality_inflated"]["logic"]["negatives"] >= 2


def test_snapshot_includes_all_modalities(temp_env):
    """Verify ObserverSnapshot collects training_modalities breakdown."""
    root, state = temp_env
    ingestor = TrainingBlockIngestor(state_dir=state)

    ingestor.ingest_logic("modus ponens", "logic", "mp", "p, p->q |- q", "held", True, 1.0)
    ingestor.ingest_game("Snake", True, 12, 0.9, "ate 3", "cat", 1.0)
    ingestor.ingest_visual("cat", "confirmed", True, 1)

    snap = ObserverSnapshot(root, state).gather()
    assert "kg" in snap
    kg = snap["kg"]
    assert "training_modalities" in kg
    mods = kg["training_modalities"]
    assert mods.get("logic", 0) >= 1
    assert mods.get("action", 0) >= 1
    assert mods.get("visual", 0) >= 1
