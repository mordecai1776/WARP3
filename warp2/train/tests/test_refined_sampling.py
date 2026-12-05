# WARP3/warp2/train/tests/test_refined_sampling.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_refined_sampling.py
#  Used by   : pytest.
#  Uses      : warp2/train/refined_sampling.py, warp2/train/training_blocks.py,
#              warp2/train/block_pairs.py, warp2/store/store.py.
#  Description:
#    Tests training refinement system: tracking block movement history, scoring
#    displacement and saturation to flag repetitive data, classifying blocks into
#    a 2D type and level matrix, and sampling minimal, tested swaths across all
#    types and levels for stable, improving training.
#  User intention (Andrew, 2026-09-26):
#    "We need to build out a system that refines the training down to what is
#    useful for improvement. This should take the current estamate of
#    improvement and the training data should get a tag that is updated that
#    has the history of training that can be used to give a score of sorts
#    of how much the data moves things and what it moves. This should give a
#    sign of repetive data to where we can take a swaft of all of the training
#    types and levels with a tested distribution that we can gather over time
#    by random sampeling to where we can use the least amount to get the most
#    stable and improveing training."
# ============================================================================
from __future__ import annotations

import tempfile
from pathlib import Path

from warp2.store.store import Store
from warp2.train.block_pairs import BlockPairs
from warp2.train.refined_sampling import (
    RefinedDistributionSampler,
    TrainingHistoryTag,
    TypeLevelClassifier,
)
from warp2.train.training_blocks import (
    TrainingBlock,
    TrainingBlockIngestor,
)


def test_training_history_tag_movement_and_saturation():
    """Verify that repeated low-movement training accumulates saturation and flags repetitive data."""
    tag = TrainingHistoryTag()
    assert tag.train_count == 0
    assert not tag.is_repetitive
    assert tag.movement_score == 1.0

    sampler = RefinedDistributionSampler()
    block = TrainingBlock(
        block_id="block_test_saturation",
        domain="code",
        subject="test_func",
        intent="test saturation tracking",
        positive={"result": 1},
        negative={"result": 0},
        weight=1.0,
        modalities=["code"],
    )

    # 1st step: moderate movement
    h1 = sampler.update_block_history(block, movement_magnitude=0.15, moved_concepts=["logic_branch"], gain=0.1)
    assert h1.train_count == 1
    assert "logic_branch" in h1.moved_concepts
    assert not h1.is_repetitive
    assert h1.movement_score > 0.3

    # Subsequent steps: low movement (<0.05) causing saturation
    for _ in range(3):
        sampler.update_block_history(block, movement_magnitude=0.01, moved_concepts=["logic_branch"], gain=0.0)

    h_saturated = sampler.get_or_create_history(block)
    assert h_saturated.train_count == 4
    assert h_saturated.saturation_level >= 0.6
    assert h_saturated.movement_score < 0.2

    # Further low movement pushes it into repetitive flag
    sampler.update_block_history(block, movement_magnitude=0.01, moved_concepts=["logic_branch"], gain=0.0)
    h_repetitive = sampler.get_or_create_history(block)
    assert h_repetitive.train_count == 5
    assert h_repetitive.is_repetitive is True

    # A high displacement step relieves saturation
    sampler.update_block_history(block, movement_magnitude=0.25, moved_concepts=["new_capability"], gain=0.2)
    h_relieved = sampler.get_or_create_history(block)
    assert "new_capability" in h_relieved.moved_concepts
    assert h_relieved.saturation_level < 0.7


def test_type_and_level_classification():
    """Verify classification of blocks into 2D (type, level) across modalities and complexities."""
    classifier = TypeLevelClassifier()

    # Basic code (level 1)
    simple_code = TrainingBlock(
        block_id="b_code_simple",
        domain="code",
        subject="add",
        intent="simple add",
        positive="x = a + b",
        negative="x = a - b",
        features={"ast_node_count": 4, "branching_factor": 1},
        modalities=["code"],
    )
    assert classifier.classify_type(simple_code) == "code"
    assert classifier.classify_level(simple_code) == 1
    assert classifier.cell(simple_code) == ("code", 1)

    # Expert code (level 4)
    complex_code = TrainingBlock(
        block_id="b_code_complex",
        domain="code",
        subject="compiler_pass",
        intent="ast transform",
        positive="def transform(): pass",
        negative="def fail(): pass",
        features={"ast_node_count": 120, "branching_factor": 8, "complexity_score": 0.85},
        modalities=["code"],
    )
    assert classifier.classify_level(complex_code) == 4
    assert classifier.cell(complex_code) == ("code", 4)

    # Logic blocks with proof steps
    logic_block = TrainingBlock(
        block_id="b_logic",
        domain="logic",
        subject="modus_ponens",
        intent="deductive step",
        positive={"proof_steps": 12, "premises": 3},
        negative={"invalid_step": True},
        modalities=["logic"],
    )
    assert classifier.classify_type(logic_block) == "logic"
    assert classifier.classify_level(logic_block) >= 3

    # Game blocks with trajectory length
    game_block = TrainingBlock(
        block_id="b_game",
        domain="game",
        subject="chess",
        intent="checkmate in 3",
        positive={"trajectory_length": 65, "actions": 3},
        negative={"blunder": True},
        modalities=["action"],
    )
    assert classifier.classify_type(game_block) == "game"
    assert classifier.classify_level(game_block) == 3


def test_stratified_distribution_sampling():
    """Verify that sample_swath draws across multiple (type, level) cells rather than clustering."""
    sampler = RefinedDistributionSampler()
    blocks: list[TrainingBlock] = []

    # Create a pool of 30 blocks spanning 3 types and 3 levels
    types = ["code", "logic", "visual"]
    for t_idx, t in enumerate(types):
        for lvl in [1, 2, 3]:
            for rep in range(3):
                b = TrainingBlock(
                    block_id=f"b_{t}_lvl{lvl}_{rep}",
                    domain=t,
                    subject=f"{t}_concept_{lvl}",
                    intent=f"teach {t} level {lvl}",
                    positive={"level": lvl},
                    negative={"level": 0},
                    weight=1.0,
                    modalities=[t],
                    features={"ast_node_count": lvl * 25 if t == "code" else 5,
                              "proof_steps": lvl * 6 if t == "logic" else 0,
                              "pixel_count": lvl * 300000 if t == "visual" else 0},
                )
                blocks.append(b)

    # Sample a swath of 9 blocks
    swath = sampler.sample_swath(blocks, count=9, random_seed=42)
    assert len(swath) == 9

    # Check cell coverage
    cells = {sampler.classifier.cell(b) for b in swath}
    sampled_types = {c[0] for c in cells}
    # All three types must be represented
    assert "code" in sampled_types
    assert "logic" in sampled_types
    assert "visual" in sampled_types
    # At least 4 distinct (type, level) cells sampled
    assert len(cells) >= 4


def test_repetitive_data_filtered_from_minimal_swath():
    """Verify that repetitive blocks are downweighted in sample_swath and excluded by pull_from_kg."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        store = Store(tmp_path / "store.db")
        ingestor = TrainingBlockIngestor(tmp_path, store=store)
        sampler = RefinedDistributionSampler(store=store)

        # Ingest fresh block and repetitive block
        bid_fresh = ingestor.ingest_code(
            concept="quick_sort",
            domain="code",
            recipe_name="sort_arr",
            code="def sort(): pass",
            test_msg="ok",
            proven=True,
        )
        bid_stale = ingestor.ingest_code(
            concept="bubble_sort",
            domain="code",
            recipe_name="bubble",
            code="def bubble(): pass",
            test_msg="ok",
            proven=True,
        )

        b_stale = ingestor.pull_from_kg(concept="bubble_sort")[0]
        # Simulate 5 training steps with zero movement
        for _ in range(5):
            sampler.update_block_history(b_stale, movement_magnitude=0.01, gain=0.0)

        # Now pull with exclude_repetitive=True
        all_blocks = ingestor.pull_from_kg(exclude_repetitive=False)
        assert len(all_blocks) >= 2

        filtered_blocks = ingestor.pull_from_kg(exclude_repetitive=True)
        block_ids = [b.block_id for b in filtered_blocks]
        assert bid_stale not in block_ids
        assert bid_fresh in block_ids

        # Test sampling prefers fresh over stale
        swath = sampler.sample_swath(all_blocks, count=1, random_seed=42)
        assert len(swath) == 1
        assert swath[0].block_id == bid_fresh


def test_block_pairs_train_step_updates_history_and_kg_store():
    """Verify BlockPairs.train_step samples swath, learns pairs, updates history, and asserts KG facts."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        store = Store(tmp_path / "store.db")
        ingestor = TrainingBlockIngestor(tmp_path, store=store)

        bid1 = ingestor.ingest_game(
            game_name="Breakout",
            won=True,
            steps=15,
            score=1.0,
            details="broke all bricks",
            theme="arcade",
            correctness=1.0,
        )
        bid2 = ingestor.ingest_code(
            concept="binary_tree",
            domain="code",
            recipe_name="insert_node",
            code="class Node: pass",
            test_msg="passed",
            proven=True,
        )

        pairs = BlockPairs(tmp_path, ingestor)
        receipt = pairs.train_step(limit=2)

        assert receipt.blocks == 2
        assert len(receipt.domains) >= 1

        # Verify training history was written to Store facts
        facts1 = store.current(subject=f"block:{bid1}")
        attrs1 = {f["attr"]: f["value"] for f in facts1 if f.get("attr")}
        assert "train_count" in attrs1
        assert int(attrs1["train_count"]) == 1
        assert "movement_score" in attrs1
        assert "is_repetitive" in attrs1

        facts2 = store.current(subject=f"block:{bid2}")
        attrs2 = {f["attr"]: f["value"] for f in facts2 if f.get("attr")}
        assert "train_count" in attrs2
        assert int(attrs2["train_count"]) == 1
        assert float(attrs2["movement_score"]) > 0.0

        # Intention (BUILD_LOG 2650): THE EYE'S SMALL BOOK IS LET GO BEFORE THE FOLDER IS. The pairs are kept in a
        # small book since 2026-11-22 and its door holds index.sqlite3 open; on Windows the temp folder could then
        # not be removed (WinError 32) and this test failed after every check in it had passed. A door opens its
        # book again by itself the next time it is used.
        from projects.behemoth_eye.eye.held_small.door import DOORS
        for door in list(DOORS.values()):
            door.close()
