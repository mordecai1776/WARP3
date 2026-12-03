# WARP3/warp2/train/tests/test_concept_space.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_concept_space.py
#  Used by   : pytest.
#  Uses      : warp2/train/concept_space.py, warp2/train/training_blocks.py.
#  Description:
#    Tests empirical concept space mapping from saved state, combinatorial
#    synergy/interference detection, cutting training blocks down to the
#    least needed, and reducing all new data before training happens.
#  User intention (Andrew, 2026-09-26):
#    "it should be done from training results it is to map out the concept
#    space the training is doing and the concept space that the a model
#    improves by through looking at the results of traing each thing several
#    time and then with others in combinations from a single saved stated
#    for each to map out what they will do to said model to weight the
#    training block and find out what things make the most to improve it.
#    Its sould use all of that to make the training blocks. This should
#    also cut that block down to the least needed with this."
#    "this should be done to all new data before training actualy happens"
# ============================================================================
from __future__ import annotations

import tempfile
from pathlib import Path

from warp2.train.concept_space import (
    ConceptDelta,
    ConceptSpaceMapper,
    ProxyConceptLearner,
)
from warp2.train.training_blocks import (
    PotentialSpaceReducer,
    TrainingBlock,
    TrainingBlockIngestor,
)


def test_saved_state_isolation():
    """Verify that training trials restore to the identical saved state without leak."""
    learner = ProxyConceptLearner(width=32)
    learner.weights = [0.1] * 32
    mapper = ConceptSpaceMapper(space_width=32)

    saved = mapper.save_state(learner)
    assert saved == [0.1] * 32

    # Mutate learner through training
    learner.learn("heavy_concept", "target")
    assert learner.weights != saved

    # Restore and verify exact baseline restored
    mapper.restore_state(learner, saved)
    assert learner.weights == saved


def test_repeated_individual_trials_and_combinations():
    """Verify repeated trials map out concept shifts, accuracy gains, and synergies."""
    learner = ProxyConceptLearner(width=64)
    mapper = ConceptSpaceMapper(space_width=64)
    saved = mapper.save_state(learner)

    item_a = {"id": "item_a", "input": "prefix_trie", "target": "tree"}
    item_b = {"id": "item_b", "input": "suffix_trie", "target": "tree"}
    probe_set = [
        {"input": "prefix_trie", "target": "tree"},
        {"input": "suffix_trie", "target": "tree"},
        {"input": "unrelated_noise", "target": "wrong"},
    ]

    # Repeated trials from saved state
    delta_a = mapper.evaluate_item(learner, saved, item_a, probe_set, repeats=3)
    assert delta_a.trials == 3
    assert delta_a.gain > 0.0
    assert len(delta_a.concept_shift) == 64

    delta_b = mapper.evaluate_item(learner, saved, item_b, probe_set, repeats=3)
    assert delta_b.gain > 0.0

    # Combinatorial trials from saved state
    synergies = mapper.evaluate_combinations(learner, saved, [item_a, item_b], probe_set)
    assert ("item_a", "item_b") in synergies


def test_cut_down_to_least_needed():
    """Verify that candidate elements are ablated and cut down to the minimal sufficient subset."""
    learner = ProxyConceptLearner(width=64)
    mapper = ConceptSpaceMapper(space_width=64)
    saved = mapper.save_state(learner)

    # 4 items: item_1 & item_2 are high-yield; item_3 is neutral; item_4 is interfering/harmful
    item_1 = {"id": "item_1", "input": "binary_search", "target": "search"}
    item_2 = {"id": "item_2", "input": "bisect_left", "target": "search"}
    item_3 = {"id": "item_3", "input": "padding_comment", "target": "search"}
    item_4 = {"id": "item_4", "input": "binary_search", "target": "wrong"}  # wrong target creates interference

    candidates = [item_1, item_2, item_3, item_4]
    probes = [
        {"input": "binary_search", "target": "search"},
        {"input": "bisect_left", "target": "search"},
    ]

    minimal = mapper.cut_to_least_needed(learner, saved, candidates, probes, target_ratio=0.95)

    # The minimal subset should keep the productive items and cut out the destructive/neutral ones
    minimal_ids = [it["id"] for it in minimal]
    assert "item_1" in minimal_ids or "item_2" in minimal_ids
    assert "item_4" not in minimal_ids
    assert len(minimal) < len(candidates)


def test_make_training_block_with_empirical_weights():
    """Verify make_training_block executes mapping, cutting, and weight derivation."""
    learner = ProxyConceptLearner(width=64)
    mapper = ConceptSpaceMapper(space_width=64)

    item_1 = {"id": "step_1", "input": "trie_insert", "target": "trie"}
    item_2 = {"id": "step_2", "input": "trie_find", "target": "trie"}
    candidates = [item_1, item_2]
    probes = [
        {"input": "trie_insert", "target": "trie"},
        {"input": "trie_find", "target": "trie"},
    ]

    block = mapper.make_training_block(
        learner=learner,
        candidate_items=candidates,
        probe_set=probes,
        domain="code",
        subject="TrieOperations",
        intent="Master trie insertion and search",
    )

    assert block.domain == "code"
    assert block.subject == "TrieOperations"
    assert block.weight >= 1.0
    assert "concept_space_map" in block.signals
    assert "net_gain" in block.signals
    assert block.provenance.get("saved_state_baseline") is True


def test_reduce_block_applied_to_new_data_before_training():
    """Verify that PotentialSpaceReducer cuts blocks and weights them before training."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ingestor = TrainingBlockIngestor(tmpdir)

        code = (
            "def solve():\n"
            "    # Useful assertion 1\n"
            "    x = 10\n"
            "    # Useful assertion 2\n"
            "    y = 20\n"
            "    return x + y\n"
        )
        block = TrainingBlock(
            block_id="b_test_reduce_01",
            domain="code",
            subject="SolveMath",
            intent="Solve simple arithmetic",
            positive={"code": code},
            negative={"defect": "SyntaxError or wrong addition"},
            weight=1.0,
            modality="code",
        )

        # Before recording, apply reduce_block
        reduced = PotentialSpaceReducer.reduce_block(block)

        # Verify concept space map is populated on the block
        assert "concept_space_map" in reduced.signals
        assert "net_gain" in reduced.signals
        assert reduced.features.get("minimal_item_count") is not None

        # Verify record_block applies reduction automatically to all new data
        bid = ingestor.record_block(block)
        pulled = ingestor.pull_from_kg(limit=5)
        assert len(pulled) == 1
        assert "concept_space_map" in pulled[0].signals


def test_the_pair_table_keeps_every_pair_and_stays_small():
    """Intention (2026-10-02): every pair's combined gain is kept once, two bytes a pair; items are named by short keys, not their whole ids (one block had reached 2.6 GB)."""
    import json
    import math
    from warp2.train.concept_space import ConceptDelta, pair_table, read_pair_table, short_key
    long_ids = [("write the part of a file " * 200) + str(i) for i in range(40)]
    deltas = {}
    for i, a in enumerate(long_ids):
        d = ConceptDelta(item_id=a, trials=3, baseline_score=0.1, mean_score=0.2, gain=0.1)
        for j, b in enumerate(long_ids):
            if i != j:
                d.synergies[b] = round((i - j) / 100.0, 2)
        deltas[a] = d
    table = pair_table(deltas)
    back = read_pair_table(table)
    assert back.shape == (40, 40) and math.isnan(float(back[0, 0]))
    assert abs(float(back[3, 1]) - 0.02) < 1e-3 and abs(float(back[1, 3]) + 0.02) < 1e-3
    assert table["keys"][5] == short_key(long_ids[5])
    key_of = {a: short_key(a) for a in long_ids}
    summary = deltas[long_ids[0]].summary(key_of)
    assert summary["pairs"] == 39 and summary["best_with"] in key_of.values() and summary["worst_with"] in key_of.values()
    old = len(json.dumps({a: d.as_dict() for a, d in deltas.items()}))
    new = len(json.dumps({key_of[a]: d.summary(key_of) for a, d in deltas.items()})) + len(json.dumps(table))
    # Intention: the cut grows with the number of items (pairs grow as its square); at 40 it is already over 30x.
    assert new * 30 < old
