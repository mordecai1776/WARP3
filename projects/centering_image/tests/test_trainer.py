# WARP3/projects/centering_image/tests/test_trainer.py
# Pathway   : WARP3/projects/centering_image/tests/test_trainer.py
# Used by   :
# Uses      :
# Description:
# User intention:

import hashlib
import json
import math
from pathlib import Path
import pytest

from projects.centering_image.trainer import TrainingBlock, TrainableModel


class MockModel(TrainableModel):
    """A simple model adapter for testing the TrainingBlock logic."""
    def __init__(self, model_id: str = "mock_model"):
        self.model_id = model_id
        self._loss_cache: dict = {}

    def loss_example(self, example: dict) -> float:
        """Return a deterministic loss based on the example's score."""
        score = example.get('score', 0.5)
        loss = score * score
        self._loss_cache[example['id']] = loss
        return loss

    def train_example(self, example: dict, weight: float) -> dict:
        """Simulate training by slightly adjusting the score."""
        score = example.get('score', 0.5)
        new_score = score + (weight * 0.01)
        example['score'] = new_score
        return example


class InfiniteLossModel(MockModel):
    def loss_example(self, example: dict) -> float:
        return float('inf')


def test_training_block_add_and_train(tmp_path):
    """Test that a TrainingBlock correctly adds examples and trains on them."""
    model = MockModel(model_id="test_model")
    block = TrainingBlock(model_id="test_model")

    image_path = tmp_path / "dummy_image.png"
    image_path.write_bytes(b"dummy_pixels")
    tag = {'tag_id': 'first_attempt'}
    score = 0.8
    readers = ['reader_1']

    added = block.add(tag, str(image_path), score, readers)

    expected_id = hashlib.sha256(b"dummy_pixels" + tag['tag_id'].encode() + b"attempt").hexdigest()
    assert added['id'] == expected_id
    assert added['score'] == score
    assert block.model_id == "test_model"
    assert len(block.examples) == 1

    # Train the model on this example
    receipt = block.train(model, step_budget=1.0)

    assert len(receipt) == 1
    row = receipt[0]
    assert row['example_id'] == added['id']
    assert math.isclose(row['share'], 1.0, rel_tol=1e-6)
    assert math.isclose(row['weight'], 1.0, rel_tol=1e-6)
    assert row['prior_training_mass'] == 0.0
    assert row['trained_mass'] == 1.0


def test_training_block_weights_calculation(tmp_path):
    """Test that the weights method correctly distributes attention."""
    model = MockModel(model_id="weighted_model")
    block = TrainingBlock(model_id="weighted_model")

    image_path = tmp_path / "dummy_image.png"
    image_path.write_bytes(b"dummy_pixels")

    # Example 1: High score (0.9) -> High loss
    block.add({'tag_id': 'high'}, str(image_path), 0.9, [])
    # Example 2: Low score (0.1) -> Low loss
    block.add({'tag_id': 'low'}, str(image_path), 0.1, [])

    weights = block.weights(model)

    assert len(weights) == 2
    assert weights[0] > weights[1]
    assert math.isclose(weights[0] + weights[1], 1.0, rel_tol=1e-6)


def test_training_block_save_and_load(tmp_path):
    """Test that saving and loading a block preserves state."""
    model = MockModel(model_id="persisted_model")
    block = TrainingBlock(model_id="persisted_model")

    image_path = tmp_path / "persisted_image.png"
    image_path.write_bytes(b"persisted_pixels")
    block.add({'tag_id': 'persisted'}, str(image_path), 0.5, [])

    temp_path = tmp_path / "test_trainer_block.json"
    block.save(temp_path)

    loaded = TrainingBlock.load(temp_path)

    assert loaded.model_id == "persisted_model"
    assert len(loaded.examples) == 1
    assert loaded.examples[0]['id'] == block.examples[0]['id']
    assert loaded.examples[0]['score'] == 0.5


def test_training_block_deduplication(tmp_path):
    """Test that adding the same raw image with the same tag deduplicates correctly."""
    model = MockModel(model_id="dedup_model")
    block = TrainingBlock(model_id="dedup_model")

    image_path = tmp_path / "dedup_image.png"
    image_path.write_bytes(b"dedup_pixels")
    tag = {'tag_id': 'same_tag'}
    score = 0.5
    readers = ['reader']

    # Add the same image twice with the same tag
    first = block.add(tag, str(image_path), score, readers)
    second = block.add(tag, str(image_path), score, readers)

    assert first is second
    assert len(block.examples) == 1

    # Now add with a different tag; it should be a new entry
    tag2 = {'tag_id': 'different_tag'}
    third = block.add(tag2, str(image_path), score, readers)

    assert first is not third
    assert len(block.examples) == 2


def test_training_block_loss_finite_assertion(tmp_path):
    """Test that the weights method raises ValueError for non-finite losses."""
    model = InfiniteLossModel(model_id="finite_model")
    block = TrainingBlock(model_id="finite_model")

    image_path = tmp_path / "finite_image.png"
    image_path.write_bytes(b"finite_pixels")
    block.add({'tag_id': 'finite'}, str(image_path), 0.5, [])

    with pytest.raises(ValueError, match="Adapter loss must be finite and nonnegative"):
        block.weights(model)
