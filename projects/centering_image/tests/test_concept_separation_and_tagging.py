# WARP3/projects/centering_image/tests/test_concept_separation_and_tagging.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/test_concept_separation_and_tagging.py
#  Used by   : pytest and unittest discovery.
#  Uses      : concept_terms, concept_separation, readers, dataset_curator.
#  Description:
#    Verifies:
#    1. Concepts visible in data are tagged with confidence scores.
#    2. Concepts matching known datasets are attached.
#    3. Concepts without datasets are tagged preemptively with confidence scores.
#    4. Concept separation analysis (co-occurrence, separability, isolated examples).
#    5. Regular score updating and re-attachment when new datasets are created.
#  User intention (Andrew, 2026-09-26):
#    "when ever data is got for a dataset or training it should have the models
#    try to see if can be attached to any known dataset. This should be done
#    with tags on the data. This should include things is does not have datasets
#    for to act as a preimptive measure. So if getting images for a cat and the
#    reader or readers see anything else in that image it should be tagged with
#    it with its cofidence score. This will act as data for later concept
#    sepration and these scores should be updated reguarly."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw
import pytest

from concept_terms import (
    discover_known_datasets,
    extract_all_tags,
    extract_concept_scores,
    tag_and_attach_concepts,
)
from concept_separation import (
    ConceptSeparationStore,
    ConceptScoreUpdater,
)
from readers import (
    test_searched_image,
)


def _make_image(path: Path, pattern: str = "circle", size: tuple[int, int] = (128, 128)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", size, color="white")
    draw = ImageDraw.Draw(im)
    if pattern == "circle":
        draw.ellipse([size[0] // 4, size[1] // 4, size[0] * 3 // 4, size[1] * 3 // 4], fill="red")
    elif pattern == "blank":
        pass
    im.save(path, format="PNG")
    return path


class MockMultiConceptReader:
    def __init__(self, score=0.92, observation="A fluffy orange cat resting on a leather sofa near a window."):
        self.name = "mock_multi_concept_reader"
        self.score = score
        self.observation = observation

    def read(self, image_path, tag):
        return {
            "name": self.name,
            "observation": self.observation,
            "difference": "No major defects",
            "score": self.score,
            "quality": {"clarity": 0.9, "shape_accuracy": 0.9},
            "detected_concepts": [
                {"concept": "cat", "confidence": 0.95},
                {"concept": "sofa", "confidence": 0.85},
                {"concept": "window", "confidence": 0.78},
            ],
            "score_kind": "explicit",
            "basis": "mock evaluation",
            "raw": self.observation,
            "model": self.name,
            "duration_seconds": 0.01,
        }


def test_extract_concept_scores_direct_and_lexical():
    """Reader detected_concepts and observation text both yield confidence scores."""
    scores = extract_concept_scores(
        observation="A tabby cat sitting on a wooden table with sunlight streaming in",
        subject="cat",
        base_score=0.9,
        detected_concepts=[
            {"concept": "cat", "confidence": 0.95},
            {"concept": "table", "confidence": 0.82},
        ],
    )

    assert "cat" in scores
    assert scores["cat"] == 0.95
    assert "table" in scores
    assert scores["table"] == 0.82
    # Inferred from observation text
    assert "sunlight" in scores
    assert scores["sunlight"] > 0.5


def test_tag_and_attach_concepts_known_vs_preemptive(tmp_path):
    """Concepts matching known datasets are attached; unattached concepts receive preemptive tags."""
    # Create fake known dataset in state/datasets/
    state_dir = tmp_path / "state"
    cat_dataset = state_dir / "datasets" / "curated_cat"
    cat_dataset.mkdir(parents=True)
    (cat_dataset / "dataset_manifest.json").write_text(json.dumps({"dataset_name": "curated_cat"}), encoding="utf-8")

    concept_scores = {
        "cat": 0.95,
        "sofa": 0.85,
        "window": 0.78,
    }

    result = tag_and_attach_concepts(concept_scores, state_dir=state_dir)

    # 1. Tags list is preserved
    assert set(result["tags"]) == {"cat", "sofa", "window"}

    # 2. Known dataset attachment
    assert "curated_cat" in result["attached_datasets"]

    # 3. Preemptive concepts without datasets
    assert "sofa" in result["preemptive_concepts"]
    assert "window" in result["preemptive_concepts"]

    # 4. Detailed concept tags structure
    tags_by_concept = {t["concept"]: t for t in result["concept_tags"]}
    assert tags_by_concept["cat"]["attached"] is True
    assert tags_by_concept["cat"]["dataset"] == "curated_cat"
    assert tags_by_concept["cat"]["preemptive"] is False
    assert tags_by_concept["cat"]["confidence"] == 0.95

    assert tags_by_concept["sofa"]["attached"] is False
    assert tags_by_concept["sofa"]["dataset"] is None
    assert tags_by_concept["sofa"]["preemptive"] is True
    assert tags_by_concept["sofa"]["confidence"] == 0.85


def test_test_searched_image_multi_concept_tagging(tmp_path):
    """test_searched_image extracts all visible concepts, confidence scores, and dataset attachments."""
    img_path = _make_image(tmp_path / "test_cat.png")
    mock = MockMultiConceptReader()

    eval_res = test_searched_image(img_path, {"name": "cat"}, readers=[mock])

    assert eval_res["passed"] is True
    assert eval_res["score"] == 0.92
    assert "cat" in eval_res["detected_concepts"]
    assert "sofa" in eval_res["detected_concepts"]
    assert eval_res["detected_concepts"]["cat"] >= 0.9
    assert eval_res["detected_concepts"]["sofa"] >= 0.8

    assert "sofa" in eval_res["preemptive_concepts"]
    assert any(ct["concept"] == "sofa" and ct["preemptive"] for ct in eval_res["concept_tags"])


def test_concept_separation_store_and_co_occurrence(tmp_path):
    """ConceptSeparationStore calculates co-occurrences, separation scores, and isolated examples."""
    store = ConceptSeparationStore(tmp_path / "state")

    # Record 3 images:
    # Image 1: Cat on a Sofa
    store.record_observation(
        image_id="img1",
        path=tmp_path / "img1.png",
        subject="cat",
        concept_scores={"cat": 0.95, "sofa": 0.85},
    )
    # Image 2: Cat on Grass (no sofa)
    store.record_observation(
        image_id="img2",
        path=tmp_path / "img2.png",
        subject="cat",
        concept_scores={"cat": 0.90, "grass": 0.80, "sofa": 0.05},
    )
    # Image 3: Sofa alone (no cat)
    store.record_observation(
        image_id="img3",
        path=tmp_path / "img3.png",
        subject="sofa",
        concept_scores={"sofa": 0.92, "living_room": 0.75, "cat": 0.0},
    )

    # 1. Co-occurrence analysis
    co = store.co_occurrences("cat", "sofa", threshold=0.4)
    assert co["count_both"] == 1
    assert co["count_a_only"] == 1
    assert co["count_b_only"] == 1

    # 2. Separation score
    sep = store.separation_score("cat", "sofa", threshold=0.4)
    # Separability = (1 + 1) / (1 + 1 + 1) = 2/3 = 0.667
    assert 0.65 <= sep <= 0.70

    # 3. Isolated training examples
    clean_cats = store.isolate_examples("cat", avoid_concepts=["sofa"], min_confidence=0.5, max_avoid_confidence=0.3)
    assert len(clean_cats) == 1
    assert clean_cats[0]["id"] == "img2"

    # 4. Preemptive dataset proposals
    proposals = store.preemptive_dataset_proposals(min_count=1, min_avg_confidence=0.5)
    concepts_proposed = [p["concept"] for p in proposals]
    assert "sofa" in concepts_proposed or "grass" in concepts_proposed


def test_regular_score_updater_reattaches_newly_created_dataset(tmp_path):
    """When a new dataset is created, ConceptScoreUpdater re-attaches previously preemptive tags."""
    state_dir = tmp_path / "state"
    state_dir.mkdir(parents=True)
    ledger_dir = state_dir / "centering_image"
    ledger_dir.mkdir(parents=True)

    # Initial ledger with a reference that had preemptive 'sofa'
    initial_ledger = {
        "references": {
            "ref123": {
                "id": "ref123",
                "subject": "cat",
                "path": str(tmp_path / "ref1.png"),
                "reader_score": 0.9,
                "tags": ["cat", "sofa"],
                "concept_scores": {"cat": 0.95, "sofa": 0.85},
                "attached_datasets": [],
                "preemptive_concepts": ["sofa"],
            }
        },
        "subjects": {"cat": "ready"},
    }
    (ledger_dir / "ledger.json").write_text(json.dumps(initial_ledger), encoding="utf-8")

    # Now create the 'curated_sofa' dataset!
    sofa_dir = state_dir / "datasets" / "curated_sofa"
    sofa_dir.mkdir(parents=True)
    (sofa_dir / "dataset_manifest.json").write_text(json.dumps({"dataset_name": "curated_sofa"}), encoding="utf-8")

    # Run regular update pass
    update_res = ConceptScoreUpdater.update_all(state_dir=state_dir, root_dir=tmp_path)

    assert update_res["updated_references"] == 1
    assert update_res["newly_attached"] >= 1

    # Verify ledger was updated: 'sofa' is now attached to 'curated_sofa'!
    updated_ledger = json.loads((ledger_dir / "ledger.json").read_text(encoding="utf-8"))
    ref_updated = updated_ledger["references"]["ref123"]
    assert "curated_sofa" in ref_updated["attached_datasets"]
    assert "sofa" not in ref_updated["preemptive_concepts"]

    # Verify concept_tags details
    sofa_tag = next(t for t in ref_updated["concept_tags"] if t["concept"] == "sofa")
    assert sofa_tag["attached"] is True
    assert sofa_tag["dataset"] == "curated_sofa"
    assert sofa_tag["preemptive"] is False
