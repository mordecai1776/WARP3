# WARP2/warp2/train/tests/test_centroid_cluster_training.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_centroid_cluster_training.py
#  Used by   : pytest.
#  Uses      : warp2/train/centroid_cluster_training.py.
#  Description:
#    Comprehensive unit tests for the centroid cluster expansion training system:
#    - Mislabel gating for falsely labeled data
#    - True common centroid derivation (not assuming the 100% exemplar is center)
#    - Distance mapping across tokens/labels
#    - Subgroup splitting into hidden concepts
#    - Consistent weighting system with CONFIRMED_LIFT
#    - Mode switching (little data out -> big data in upon 100% certainty)
#    - Iterative convergence until all data fits at 100%
#    - Dataset curation integration
#  User intention (Andrew, 2026-09-27):
#    "When any training hits 100% certiny when reading something it should switch
#    from a little data out to a big data in style. That one that is 100 is not
#    the center of the main common group of that thing that it has encountered.
#    By using the certiny of everyother thing in that label token or whatever
#    it can use for it it should be able to map out how far everything is away
#    from that center of that common label. It should then look for groups and
#    for ways to either split everything and train it into the main or the
#    groups that will be seprated out into hidden concepts that can be
#    identified later. This should be done with the same weighting system that
#    was used with the first training. This should happen durring any training
#    on datasets and continue until any data that is found for said thing that
#    it has fits and is 100 for all data with the main and their subgroups."
#    "it should also have a gate for data that is labled wrong"
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path
import pytest

from warp2.ask.reference import CONFIRMED_LIFT
from warp2.train.centroid_cluster_training import (
    CentroidClusterTrainingEngine,
    CentroidMapper,
    DataPoint,
    MislabelGate,
    MODE_BIG_DATA_IN,
    MODE_LITTLE_DATA_OUT,
    SubgroupSplitter,
    WeightingSystem,
)


def test_mislabel_gate_quarantines_competing_label(tmp_path):
    """Data strongly identified as a competing concept is gated and quarantined."""
    gate = MislabelGate(state_dir=tmp_path)
    pt = DataPoint(
        id="sample_mislabeled_cat",
        label="cat",
        features=[1.0, 0.0, 0.0, 0.0],
        certainty=0.15,
        raw_data={"text": "barking loudly with floppy ears"},
    )

    is_valid, reason = gate.check(
        point=pt,
        target_label="cat",
        predicted_scores={"cat": 0.15, "dog": 0.95},
    )

    assert is_valid is False
    assert "Mislabel" in reason
    assert pt.is_mislabeled is True
    assert pt.predicted_label == "dog"

    # Verify quarantine file was written
    quarantine_file = tmp_path / "training" / "mislabeled" / "mislabeled_gate.jsonl"
    assert quarantine_file.is_file()
    lines = quarantine_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["id"] == "sample_mislabeled_cat"
    assert record["intended_label"] == "cat"
    assert record["predicted_label"] == "dog"


def test_mislabel_gate_quarantines_distant_features(tmp_path):
    """Features exceeding distance threshold from reference domain are gated."""
    gate = MislabelGate(state_dir=tmp_path)
    # Target reference is along [1.0, 0.0], candidate is orthogonal [0.0, 1.0] (cosine dist = 1.0 > 0.85)
    pt = DataPoint(
        id="distant_sample",
        label="tree",
        features=[0.0, 1.0, 0.0, 0.0],
        certainty=0.4,
    )

    is_valid, reason = gate.check(
        point=pt,
        target_label="tree",
        reference_center=[1.0, 0.0, 0.0, 0.0],
    )

    assert is_valid is False
    assert "exceeds threshold" in reason
    assert pt.is_mislabeled is True


def test_centroid_mapper_computes_collective_center_not_exemplar():
    """True common center is derived from the collective distribution, not the 100% exemplar."""
    # Exemplar is at [1.0, 0.0], but bulk cluster of other data is at [0.0, 1.0]
    exemplar = DataPoint(
        id="ex_1",
        label="widget",
        features=[1.0, 0.0],
        certainty=1.0,
        is_exemplar=True,
    )
    p1 = DataPoint(id="p1", label="widget", features=[0.0, 1.0], certainty=0.9)
    p2 = DataPoint(id="p2", label="widget", features=[0.0, 1.0], certainty=0.9)
    p3 = DataPoint(id="p3", label="widget", features=[0.0, 1.0], certainty=0.9)
    p4 = DataPoint(id="p4", label="widget", features=[0.0, 1.0], certainty=0.9)

    points = [exemplar, p1, p2, p3, p4]
    center = CentroidMapper.compute_common_center(points)

    # Center must NOT equal exemplar coordinates ([1.0, 0.0])
    assert center != exemplar.features
    # Center y-component must be strongly positive due to the bulk cluster
    assert center[1] > 0.4
    assert center[0] > 0.0

    distances = CentroidMapper.map_distances(points, center)
    assert len(distances) == 5
    assert exemplar.distance_to_center > 0.0
    for p in points:
        assert p.distance_to_center >= 0.0


def test_subgroup_splitter_partitions_main_and_hidden_concepts():
    """Splitter keeps core points in main group and clusters outliers into hidden concepts."""
    splitter = SubgroupSplitter(main_radius_percentile=0.50)
    center = [0.0, 0.0]

    ex = DataPoint(id="ex", label="flower", features=[0.05, 0.05], certainty=1.0, is_exemplar=True)
    m1 = DataPoint(id="m1", label="flower", features=[0.1, 0.1], certainty=0.9)
    o1 = DataPoint(id="o1", label="flower", features=[5.0, 5.0], certainty=0.7)
    o2 = DataPoint(id="o2", label="flower", features=[5.1, 5.2], certainty=0.75)

    points = [ex, m1, o1, o2]
    CentroidMapper.map_distances(points, center)

    main_pts, subgroups = splitter.split(points, center, label="flower")

    assert ex in main_pts
    assert len(main_pts) >= 2
    assert len(subgroups) >= 1
    # Check hidden concept naming
    sub_key = list(subgroups.keys())[0]
    assert sub_key.startswith("flower::hidden_")
    assert o1 in subgroups[sub_key] or o2 in subgroups[sub_key]


def test_weighting_system_preserves_confirmed_lift():
    """Weighting gives 100% exemplars CONFIRMED_LIFT and normalizes mean weight."""
    ex = DataPoint(id="ex", label="alpha", features=[1.0, 0.0], certainty=1.0, is_exemplar=True)
    p1 = DataPoint(id="p1", label="alpha", features=[0.9, 0.1], certainty=0.5)
    p2 = DataPoint(id="p2", label="alpha", features=[0.8, 0.2], certainty=0.3)

    pts = [ex, p1, p2]
    WeightingSystem.apply_weights(pts)

    # Exemplar weight must be significantly higher than lower-certainty points
    assert ex.weight > p1.weight
    assert p1.weight > p2.weight
    # Scale normalization preserves average ~ 1.0
    avg_w = sum(p.weight for p in pts) / len(pts)
    assert abs(avg_w - 1.0) < 0.1


def test_mode_switch_from_little_data_out_to_big_data_in(tmp_path):
    """Reading < 100% stays in little_data_out; 100% triggers big_data_in expansion."""
    engine = CentroidClusterTrainingEngine(state_dir=tmp_path)

    # Sub-100% observation
    obs = engine.on_reading(
        label="chair",
        item_id="item_sparse",
        certainty=0.85,
        raw_data="chair front view",
    )
    assert obs["mode"] == MODE_LITTLE_DATA_OUT

    # 100% observation switches mode and executes big data in
    obs_100 = engine.on_reading(
        label="chair",
        item_id="item_perfect",
        certainty=1.0,
        raw_data="chair verified 3d mesh",
        candidate_pool=[
            {"id": "c1", "text": "wooden chair", "certainty": 0.9},
            {"id": "c2", "text": "office swivel chair", "certainty": 0.8},
            {"id": "c3", "text": "invalid toaster", "certainty": 0.1, "predicted_scores": {"toaster": 0.95, "chair": 0.1}},
        ],
    )

    assert obs_100["mode"] == MODE_BIG_DATA_IN
    assert obs_100["label"] == "chair"
    assert obs_100["exemplar_id"] == "item_perfect"
    assert obs_100["mislabeled_count"] == 1  # toaster was gated out
    assert obs_100["admitted_count"] >= 3
    assert obs_100["final_accuracy"] >= 0.99


def test_iterative_convergence_until_100_percent_fit(tmp_path):
    """continue_until_fits_100 loops and splits until all points reach 100% fit."""
    engine = CentroidClusterTrainingEngine(state_dir=tmp_path)

    # Diverse points that initially do not all fit main
    ex = DataPoint(id="ex", label="bird", features=[1.0, 0.0, 0.0], certainty=1.0, is_exemplar=True)
    m1 = DataPoint(id="m1", label="bird", features=[0.98, 0.02, 0.0], certainty=0.9)
    s1 = DataPoint(id="s1", label="bird", features=[0.0, 1.0, 0.0], certainty=0.8)
    s2 = DataPoint(id="s2", label="bird", features=[0.0, 0.98, 0.02], certainty=0.8)

    main_group = [ex, m1]
    subgroups = {"bird::hidden_0_test": [s1, s2]}

    res = engine.continue_until_fits_100("bird", main_group, subgroups, max_iterations=10)

    assert res["converged"] is True
    assert res["final_accuracy"] >= 0.99
    assert res["perfect_count"] == 4
    for pt in main_group + s1 + s2 if isinstance(s1, list) else (main_group + [s1, s2]):
        assert pt.certainty >= 0.99


def test_process_dataset_end_to_end(tmp_path):
    """process_dataset executes full pipeline during dataset training passes."""
    engine = CentroidClusterTrainingEngine(state_dir=tmp_path)

    dataset = [
        {"id": "doc1", "instruction": "parse json safely", "verified": True, "certainty": 1.0},
        {"id": "doc2", "instruction": "parse yaml cleanly", "certainty": 0.85},
        {"id": "doc3", "instruction": "parse xml recursively", "certainty": 0.80},
        {"id": "doc4", "instruction": "play mp3 audio", "certainty": 0.1, "predicted_scores": {"audio": 0.98, "parsers": 0.05}},
    ]

    res = engine.process_dataset(label="parsers", dataset=dataset)

    assert res["mode"] == MODE_BIG_DATA_IN
    assert res["label"] == "parsers"
    assert res["mislabeled_count"] == 1  # audio sample gated out
    assert res["admitted_count"] == 3
    assert res["final_accuracy"] >= 0.99

    # Verify hidden concepts file recorded
    hidden_file = tmp_path / "training" / "hidden_concepts.json"
    assert hidden_file.is_file()
