# WARP2/warp2/train/tests/test_universal_block.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_universal_block.py
#  Used by   : pytest
#  Uses      : warp2/models/model_customizer.py,
#              warp2/train/block_pairs.py, warp2/train/training_blocks.py
#  Description:
#    Tests for warp2/models/model_customizer.py, warp2/train/block_pairs.py,
#    warp2/train/training_blocks.py.
#  User intention:
#    The same as the file it tests: see the header of
#    warp2/models/model_customizer.py and warp2/train/block_pairs.py.
# ============================================================================
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from warp2.models.model_customizer import ModelCustomizer
from warp2.train.block_pairs import BlockPairs
from warp2.train.training_blocks import (
    ALL_MODALITIES,
    PotentialSpaceReducer,
    TrainingBlock,
    TrainingBlockIngestor,
    UniversalTrainingBlock,
)


@pytest.fixture
def temp_state_dir(tmp_path: Path) -> Path:
    state_dir = tmp_path / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    return state_dir


def test_universal_block_backward_compatibility():
    """Verify TrainingBlock is an alias of UniversalTrainingBlock and backwards-compatible."""
    assert TrainingBlock is UniversalTrainingBlock
    b = TrainingBlock(
        block_id="b1",
        domain="code",
        subject="quicksort",
        intent="implement sorting",
        positive="def quicksort(): pass",
        negative="def quicksort(): infinite_loop()",
        weight=1.0,
    )
    assert isinstance(b, UniversalTrainingBlock)
    assert b.modality == "code"
    assert "code" in b.modalities
    assert "code" in b.signals
    assert b.concept_aspect["concept_name"] == "code_quicksort"
    assert b.action_aspect["action_target"] == "def quicksort(): pass"


def test_smooth_gate_and_confidence():
    """Verify Intent 1: gate = sigmoid(pos - neg) and confidence = 2 * |gate - 0.5|."""
    # Strong positive with small negative defect
    pos_block = UniversalTrainingBlock(
        block_id="b_pos",
        domain="logic",
        subject="modus_ponens",
        intent="deductive step",
        positive={"proof": "P, P->Q |- Q"},
        negative={"defect": "affirming_consequent", "severity": 0.2},
        weight=2.0,
        features={"score:soundness": 1.0, "logic:truth": 1.0},
    )
    gate = pos_block.compute_gate()
    assert 0.5 < gate <= 1.0
    assert 0.0 < pos_block.confidence <= 1.0

    # Defect-heavy negative block
    neg_block = UniversalTrainingBlock(
        block_id="b_neg",
        domain="logic",
        subject="fallacy",
        intent="fallacious step",
        positive={"proof": "invalid"},
        negative={"defect": "affirming_consequent", "severity": 3.0},
        weight=0.5,
        features={"score:soundness": 0.1},
    )
    neg_gate = neg_block.compute_gate()
    assert neg_gate < 0.5
    assert neg_block.confidence > 0.0


def test_block_pairs_teach_each_domain_and_everything(temp_state_dir: Path):
    """Intention: a block's right and wrong go to its domain's part of the Eye and to the Eye as a whole."""
    ingestor = TrainingBlockIngestor(temp_state_dir)
    ingestor.ingest_game("Snake", True, 12, 0.9, "steered left round the wall", "cat", 1.0)
    receipt = BlockPairs(temp_state_dir, ingestor).train_step(limit=1)
    assert receipt.blocks == 1 and receipt.domains == ["game"]
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    assert {"blocks: game", "everything: vector"} <= set(EyeBook(temp_state_dir).tasks())
    again = BlockPairs(temp_state_dir, ingestor).train_step(limit=1)
    assert again.walked_to == 1 and again.of == 1