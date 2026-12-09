# WARP3/projects/behemoth_eye/eye/tests/test_synthetic_merge_and_same_concept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_synthetic_merge_and_same_concept.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye (Eye, growth/gaps.py, growth/close.py,
#              growth/same_concept.py, growth/fork.py, keeping.py); torch.
#  Description:
#    Tests synthetic-to-concept merging and the other concept-identity cases:
#      1. A named synthetic pair merges into a real concept pair once measured
#         as the same concept (fails on the old code, which dropped `close`
#         gaps for named pairs).
#      2. When no concept exists yet (not found yet), unrelated synthetic pairs
#         stay unmerged; duplicate synthetic pairs that measure alike collapse
#         into one waiting cluster.
#      3. Two different real concepts that answer as the same concept are
#         linked non-destructively (`same_concepts`) and cross-distilled, with
#         exact Fork rollback and save/load persistence.
#      4. Broader/narrower pairs (subset/superset) are guarded from false
#         merging and recorded as `broader` links.
#      5. Standing opposites are never merged and recorded as `opposite` links.
#      6. One name covering two distinct clusters (homonym) splits into two
#         hidden sub-senses linked under it.
#  User intention (Andrew, 2026-12-09): "The synthetic pairs should have a
#    system to merge them into concept pairs and if there are none there it
#    just means they have not been found yet there should also be a system to
#    handel other cases like when different things are the same concept."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.growth.close import merge_close  # noqa: E402
from behemoth_eye.eye.growth.fork import Fork  # noqa: E402
from behemoth_eye.eye.growth.gaps import find_gaps  # noqa: E402
from behemoth_eye.eye.growth.same_concept import (  # noqa: E402
    apply_homonym_split,
    apply_relation_links,
    homonym_splits,
    link_same_concept,
    relation_cases,
)
from behemoth_eye.eye.keeping import load, save  # noqa: E402


def test_named_synthetic_merges_into_real_concept_when_measured_alike():
    """A named synthetic pair (e.g. 'automobile') merges into real concept 'car' when measured alike."""
    eye = Eye(slots=4, device="cpu")
    eye.define("car", "a wheeled motor vehicle", "Andrew")
    eye.define("tree", "a woody plant", "Andrew")
    syn = eye.concepts.add_synthetic("automobile", "warp")
    eye.concept_activation.join(syn.name)

    torch.manual_seed(7)
    for _ in range(50):
        car_sig = torch.rand(16) * 2 - 1
        tree_sig = torch.rand(16) * 2 - 1
        auto_sig = (car_sig + (torch.rand(16) * 2 - 1) * 0.05).clamp(-1, 1)
        eye.concept_relations.saw({"car": car_sig, "tree": tree_sig, "automobile": auto_sig})

    gaps = find_gaps(eye)
    close_names = [g["names"] for g in gaps if g["kind"] == "close"]
    assert ["automobile", "car"] in close_names, f"expected named synthetic -> concept close gap, got {gaps}"
    merge_close(eye, "automobile", "car")
    assert "automobile" not in eye.concepts.pairs
    assert eye.named("automobile") == "car"


def test_synthetic_stays_unmerged_when_no_concept_found_yet_and_duplicates_cluster():
    """With no concepts yet, unrelated synthetic pairs stay waiting; duplicate synthetic pairs cluster."""
    eye = Eye(slots=4, device="cpu")
    for name in ("tok_a", "tok_b", "tok_a_dup"):
        eye.concept_activation.join(eye.concepts.add_synthetic(name, "warp").name)
    holder = eye.concepts.add_holder(["unseen_tok"], "warp")
    eye.concept_activation.join(holder.name)

    torch.manual_seed(11)
    for _ in range(50):
        sig_a = torch.rand(16) * 2 - 1
        sig_b = torch.rand(16) * 2 - 1
        sig_dup = (sig_a + (torch.rand(16) * 2 - 1) * 0.05).clamp(-1, 1)
        eye.concept_relations.saw({"tok_a": sig_a, "tok_b": sig_b, "tok_a_dup": sig_dup})

    gaps = find_gaps(eye)
    # Unrelated synthetic pairs and unnamed synthetic holder with no concepts present are NOT force-merged.
    sources = [g["names"][0] for g in gaps]
    assert "tok_b" not in sources
    assert holder.name not in sources
    # Duplicate synthetic pairs that measure alike collapse into one waiting cluster.
    close_pairs = [set(g["names"]) for g in gaps if g["kind"] == "close"]
    assert {"tok_a", "tok_a_dup"} in close_pairs


def test_different_real_concepts_that_are_the_same_concept_link_without_retiring(tmp_path):
    """Two different person-defined concepts answering alike link in same_concepts without deleting either."""
    eye = Eye(slots=4, device="cpu")
    eye.define("sofa", "upholstered seat", "Andrew")
    eye.define("couch", "long seat", "Andrew")
    eye.define("lamp", "light source", "Andrew")

    torch.manual_seed(13)
    for _ in range(50):
        s = torch.rand(16) * 2 - 1
        l = torch.rand(16) * 2 - 1
        c = (s + (torch.rand(16) * 2 - 1) * 0.05).clamp(-1, 1)
        eye.concept_relations.saw({"sofa": s, "couch": c, "lamp": l})

    gaps = find_gaps(eye)
    same_gaps = [set(g["names"]) for g in gaps if g["kind"] == "same_concept"]
    assert {"sofa", "couch"} in same_gaps, f"expected same_concept gap, got {gaps}"

    # Verify Fork rollback restores same_concepts cleanly.
    fork = Fork(eye, ["sofa", "couch"])
    link_same_concept(eye, "sofa", "couch")
    assert "sofa" in eye.concepts.pairs and "couch" in eye.concepts.pairs
    assert eye.same_as("sofa") == {"sofa", "couch"}
    fork.undo(eye)
    assert eye.same_as("sofa") == {"sofa"}

    # Re-apply and verify save/load round-trip.
    link_same_concept(eye, "sofa", "couch")
    save_path = tmp_path / "eye.pt"
    save(eye, save_path)
    loaded = load(save_path, device="cpu")
    assert loaded.same_as("sofa") == {"sofa", "couch"}
    assert "sofa" in loaded.concepts.pairs and "couch" in loaded.concepts.pairs


def test_broader_narrower_and_opposites_are_linked_not_merged():
    """Subset/superset ('cat' inside 'animal') and opposites ('hot'/'cold') are linked, never merged."""
    eye = Eye(slots=4, device="cpu")
    eye.define("animal", "living creature", "Andrew")
    eye.define("hot", "high heat", "Andrew")
    eye.define("cold", "low heat", "Andrew")
    cat = eye.concepts.add_synthetic("cat", "warp")
    eye.concept_activation.join(cat.name)

    # animal is positive on 80% of samples; cat is positive only on a strict subset (20%) where animal is positive.
    for _ in range(40):
        animal = torch.tensor([1.0] * 16 + [-1.0] * 4)
        cat_v = torch.tensor([1.0] * 4 + [-1.0] * 16)
        hot = torch.tensor([1.0, -1.0] * 10)
        cold = -hot
        eye.concept_relations.saw({"animal": animal, "cat": cat_v, "hot": hot, "cold": cold})

    gaps = find_gaps(eye)
    merged = [set(g["names"]) for g in gaps if g["kind"] in ("close", "merge", "same_concept")]
    assert {"cat", "animal"} not in merged, f"broader/narrower must not merge: {gaps}"
    assert {"hot", "cold"} not in merged, f"opposites must not merge: {gaps}"

    cases = relation_cases(eye)
    apply_relation_links(eye, cases)
    assert "cat" in eye.concept_links["broader"].get("animal", {})
    assert "cold" in eye.concept_links["opposite"].get("hot", {})


def test_homonym_same_name_two_distinct_concepts_splits_into_sub_senses():
    """A single concept whose held-back positives form two opposing clusters splits into two hidden sub-senses."""
    eye = Eye(slots=4, device="cpu")
    bank = eye.define("bank", "financial institution or river edge", "Andrew")
    # Two opposite clusters of positive examples in held_x.
    width = bank.pair.normal.width
    c1 = torch.zeros(width)
    c1[0] = 1.0
    c2 = torch.zeros(width)
    c2[0] = -1.0
    torch.manual_seed(17)
    for _ in range(4):
        bank.pair.normal.held_x.append(c1 + torch.randn(width) * 0.05)
        bank.pair.normal.held_t.append(torch.tensor([1.0, 0.0]))
        bank.pair.normal.held_x.append(c2 + torch.randn(width) * 0.05)
        bank.pair.normal.held_t.append(torch.tensor([1.0, 0.0]))

    splits = homonym_splits(eye)
    assert any(g["names"] == ["bank"] and g["kind"] == "split_homonym" for g in splits), f"expected split, got {splits}"
    split_gap = next(g for g in splits if g["names"] == ["bank"])
    res = apply_homonym_split(eye, "bank", split_gap["side"])
    assert len(res["senses"]) == 2
    assert eye.concept_links["senses"]["bank"] == res["senses"]
    for s in res["senses"]:
        assert s in eye.concepts.pairs
