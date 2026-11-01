# WARP2/warp2/train/tests/test_training_blocks.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_training_blocks.py
#  Used by   : pytest
#  Uses      : warp2/train/training_blocks.py
#  Description:
#    Tests for warp2/train/training_blocks.py.
#  User intention:
#    The same as the file it tests: see the header of
#    warp2/train/training_blocks.py.
# ============================================================================
from pathlib import Path
from warp2.train.training_blocks import (
    TrainingBlock,
    PotentialSpaceReducer,
    TrainingBlockIngestor,
)

def test_training_block_creation_and_serialization():
    block = TrainingBlock(
        block_id="b_test_01",
        domain="code",
        subject="quicksort",
        intent="implement in-place partition",
        positive={"code": "def partition(): pass", "verified": True},
        negative={"defect": "infinite recursion on duplicate pivot"},
        weight=1.5,
        features={"syntax_depth": 0.8, "branch_count": 0.5},
    )
    d = block.as_dict()
    assert d["block_id"] == "b_test_01"
    assert d["domain"] == "code"
    assert d["weight"] == 1.5
    assert block.potential_energy() > 1.0

    restored = TrainingBlock.from_dict(d)
    assert restored.block_id == block.block_id
    assert restored.subject == block.subject
    assert restored.intent == block.intent
    assert restored.features == d["features"]

def test_potential_space_reducer_balance():
    reducer = PotentialSpaceReducer()
    raw_block = TrainingBlock(
        block_id="b_test_02",
        domain="logic",
        subject="modus_ponens",
        intent="deduce conclusion from premise",
        positive="If P then Q; P; therefore Q",
        negative="",  # Missing negative boundary
        weight=1.0,
        features={"signal": 2.5},  # Exceeds max norm
    )
    balanced = reducer.balance_block(raw_block)
    # Check that negative boundary was synthesized to prevent representation collapse
    assert balanced.negative != ""
    assert "counter-example" in str(balanced.negative).lower() or "defect" in str(balanced.negative).lower()
    # Check feature normalization
    assert balanced.features["signal"] <= 1.0

def test_training_block_ingestor_lifecycle(tmp_path: Path):
    ingestor = TrainingBlockIngestor(state_dir=tmp_path)

    # 1. Ingest code
    b_code = ingestor.ingest_code(
        concept="sorting",
        domain="algorithms",
        recipe_name="mergesort",
        code="def mergesort(arr): ...",
        test_msg="All 10 tests passed",
        proven=True,
        time_ms=12.5,
    )
    assert b_code

    # 2. Ingest logic
    b_logic = ingestor.ingest_logic(
        concept="syllogism",
        domain="deductive_logic",
        proof_name="barbara",
        rule_or_proof="All M are P; All S are M; therefore All S are P",
        test_msg="Valid first-figure deduction",
        proven=True,
        time_ms=5.0,
    )
    assert b_logic

    # 3. Ingest visual
    b_visual = ingestor.ingest_visual(
        subject="cuboid_perspective",
        status="generated",
        approved=True,
        rounds=3,
        reference_path="render.png",
    )
    assert b_visual

    # 4. Ingest game
    b_game = ingestor.ingest_game(
        game_name="Sokoban",
        won=True,
        steps=18,
        score=0.95,
        details="Pushed all 4 crates to targets",
        theme="warehouse",
        correctness=1.0,
    )
    assert b_game

    # 5. Ingest fleet trial
    b_fleet = ingestor.ingest_fleet_trial(
        model="qwen3:4b",
        task="reverse_linked_list",
        domain="code",
        outcome="ok",
        failure_type="",
        score=1.0,
        prompt="Reverse a singly linked list",
        response="class Solution: ...",
    )
    assert b_fleet

    # 6. Ingest project build
    b_proj = ingestor.ingest_project_build(
        project="behemoth_eye",
        area="apex/core/firing_rule.py",
        target_file="projects/behemoth_eye/apex/core/firing_rule.py",
        candidate_code="def fire(): pass",
        gate_accepted=True,
        gate_reasons=["Passed AST", "Passed imports", "Closed gap"],
    )
    assert b_proj

    # Intention (BUILD_LOG 936; Andrew 2026-10-29: "All of the things that have been done should be training"):
    # the fleet trial is kept and is a training block like the rest; only a held-out check stays out.
    import json
    recorded = [json.loads(line) for line in ingestor.blocks_file.read_text().splitlines()]
    fleet = next(row for row in recorded if row["block_id"] == b_fleet)
    assert "measurement_only" not in fleet["provenance"]
    loaded = ingestor.load_blocks(limit=100)
    assert b_fleet in {b.block_id for b in loaded}
    assert b_proj not in {b.block_id for b in loaded}
    assert all(isinstance(b, TrainingBlock) for b in loaded)
    assert all(b.positive and b.negative for b in loaded)


def test_only_behavior_verified_builds_teach_positive_code(tmp_path):
    """Intention: both legacy and new untested acceptances are audit-only."""
    import json
    ingestor = TrainingBlockIngestor(tmp_path)
    fields = dict(project="p", area="shape", target_file="projects/p/shape.py",
                  candidate_code="def shape(x): return x * 2", gate_accepted=True)
    unproven = ingestor.ingest_project_build(**fields)
    proven = ingestor.ingest_project_build(**fields, behavior_verified=True)
    assert [b.block_id for b in ingestor.load_blocks()] == [proven]
    rows = [json.loads(line) for line in ingestor.blocks_file.read_text().splitlines()]
    assert len(rows) == 2 and rows[0]["block_id"] == unproven
    assert rows[0]["positive"]["code"] == ""
    rows[0]["provenance"].pop("behavior_verified")
    with ingestor.blocks_file.open("a") as f:
        f.write(json.dumps(rows[0]) + "\n")
    assert [b.block_id for b in ingestor.load_blocks()] == [proven]
