# WARP2/projects/behemoth_eye/eye/tests/test_in_flight_capture.py
# Pathway   : Eye / in-flight capture tests.
# Used by   : pytest and test suites.
# Uses      : InFlightCapture with isolated tmp_path; TagLayer, Shape, Look; pytest and standard library.
# Description: verify raw cascade publication, omission declarations, pacing and integrity.
# User intention: preserve active work through bounded worker diagnostics; validate with isolated fixtures.
"""Tests for raw in-flight capture manifest publication, omission declarations, pacing, and tamper resistance."""

from __future__ import annotations

import json
from pathlib import Path
import pytest
from projects.behemoth_eye.eye.in_flight_capture import (
    InFlightCapture,
    RAW_CAPTURE_SCHEMA_VERSION,
    RAW_CAPTURE_SCOPE,
    RAW_CAPTURE_LABEL,
    DEFAULT_OMISSIONS,
)


def test_in_flight_capture_manifest_structure(tmp_path):
    """Manifest matches Codex-116 contract schema exactly."""
    capture = InFlightCapture(archive_dir=tmp_path / "archive", child_mark="20360-test")
    cascade_id = "af4daf066b19431aa816ffc5339376ad"

    compact_records = {"looks_done": 24000, "unexplained_count": 9628}
    tag_summary = {"sample_size": 256, "total_tags": 12920021, "readable_tags": 391017}

    ack = capture.capture_raw_generation(
        cascade_id=cascade_id,
        piece="piece 1",
        boundary="after_unexplained_look",
        cursor=24001,
        compact_records=compact_records,
        tag_summary=tag_summary,
    )

    assert ack["status"] == "acknowledged"
    assert ack["generation"] == 1

    manifest_path = Path(ack["manifest_path"])
    assert manifest_path.exists()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == RAW_CAPTURE_SCHEMA_VERSION
    assert manifest["scope"] == RAW_CAPTURE_SCOPE
    assert manifest["label"] == RAW_CAPTURE_LABEL
    assert manifest["resume_supported"] is False
    assert manifest["cascade_id"] == cascade_id
    assert manifest["boundary"] == "after_unexplained_look"
    assert manifest["cursor"] == 24001
    assert "compact_records" in manifest["payloads"]
    assert "tag_summary" in manifest["payloads"]
    assert manifest["coverage"]["complete_tags"] is False
    assert manifest["coverage"]["raw_unexplained_vectors"] is False
    assert "complete_tag_instances" in manifest["coverage"]["omissions"]
    assert "raw_unexplained_vectors" in manifest["coverage"]["omissions"]


def test_in_flight_capture_publishes_manifest_last(tmp_path):
    """Payloads are written and checksummed before manifest publication."""
    capture = InFlightCapture(archive_dir=tmp_path / "archive")
    cascade_id = "9cb282dd75c647e3bfb181b62cac27fd"

    compact_records = {"piece": "piece 1", "metrics": {"cycles": 8}}
    tag_summary = {"total_tags": 3373463}

    ack = capture.capture_raw_generation(
        cascade_id=cascade_id,
        piece="piece 1",
        boundary="cascade_completed",
        cursor=184417,
        compact_records=compact_records,
        tag_summary=tag_summary,
    )

    target_dir = Path(ack["target_directory"])
    records_file = target_dir / "compact_records.json"
    tag_file = target_dir / "tag_summary.json"
    manifest_file = target_dir / "manifest.json"

    assert records_file.exists()
    assert tag_file.exists()
    assert manifest_file.exists()

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert manifest["payloads"]["compact_records"]["size_bytes"] == len(records_file.read_bytes())
    assert manifest["payloads"]["tag_summary"]["size_bytes"] == len(tag_file.read_bytes())


def test_in_flight_capture_explicitly_reports_summary_omissions(tmp_path):
    """Custom omission lists are preserved to report partial scope transparently."""
    capture = InFlightCapture(archive_dir=tmp_path / "archive")
    custom_omissions = ["raw_image_buffer", "dense_covariance_matrix", "transient_activations"]

    ack = capture.capture_raw_generation(
        cascade_id="test-cascade-id",
        piece="piece 2",
        boundary="after_unexplained_look",
        cursor=100,
        compact_records={},
        tag_summary={},
        coverage_omissions=custom_omissions,
    )

    manifest = json.loads(Path(ack["manifest_path"]).read_text(encoding="utf-8"))
    assert manifest["coverage"]["omissions"] == custom_omissions
    assert manifest["coverage"]["raw_unexplained_vectors"] is True  # because not in custom omissions


def test_in_flight_capture_generation_sequencing(tmp_path):
    """Multiple in-flight captures increment generation and preserve isolation."""
    capture = InFlightCapture(archive_dir=tmp_path / "archive")

    ack1 = capture.capture_raw_generation(
        cascade_id="cascade-1",
        piece="p1",
        boundary="b1",
        cursor=10,
        compact_records={"val": 1},
        tag_summary={},
    )
    ack2 = capture.capture_raw_generation(
        cascade_id="cascade-1",
        piece="p1",
        boundary="b2",
        cursor=20,
        compact_records={"val": 2},
        tag_summary={},
    )

    assert ack1["generation"] == 1
    assert ack2["generation"] == 2
    assert capture.current_generation == 2
    assert ack1["target_directory"] != ack2["target_directory"]

    generations = capture.list_generations()
    assert len(generations) == 2
    assert generations[0]["generation"] == 1
    assert generations[1]["generation"] == 2


def test_in_flight_capture_monotonic_restart_from_disk(tmp_path):
    """A fresh InFlightCapture instance resumes from the highest gen_ on disk."""
    archive = tmp_path / "archive"
    archive.mkdir(parents=True)
    # Pre-existing generations from earlier run or prior process
    (archive / "gen_000005_priorcas_childA").mkdir()
    (archive / "gen_000005_priorcas_childA" / "compact_records.json").write_bytes(b"{}")
    (archive / "gen_000005_priorcas_childA" / "tag_summary.json").write_bytes(b"{}")
    (archive / "gen_000005_priorcas_childA" / "manifest.json").write_text(
        json.dumps({
            "generation": 5, "cascade_id": "priorcas", "status": "published",
            "payloads": {
                "compact_records": {"file": "compact_records.json", "size_bytes": 2, "sha256": "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"},
                "tag_summary": {"file": "tag_summary.json", "size_bytes": 2, "sha256": "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"},
            }
        }), encoding="utf-8"
    )

    # New capture instance
    new_capture = InFlightCapture(archive_dir=archive)
    assert new_capture.current_generation == 5

    ack = new_capture.capture_raw_generation(
        cascade_id="newcas123",
        piece="p1",
        boundary="b1",
        cursor=1,
        compact_records={},
        tag_summary={},
    )
    assert ack["generation"] == 6
    assert "gen_000006_newcas12" in ack["target_directory"]


def test_in_flight_capture_cross_process_no_overwrite(tmp_path):
    """Codex-117 reproduction 2: two writers with the same cascade_id do not overwrite each other."""
    archive = tmp_path / "archive"
    cascade_id = "same_cascade_id"

    writer1 = InFlightCapture(archive_dir=archive, child_mark="child-A")
    ack1 = writer1.capture_raw_generation(
        cascade_id=cascade_id,
        piece="piece1",
        boundary="b1",
        cursor=10,
        compact_records={"worker": "A"},
        tag_summary={},
    )

    writer2 = InFlightCapture(archive_dir=archive, child_mark="child-B")
    ack2 = writer2.capture_raw_generation(
        cascade_id=cascade_id,
        piece="piece1",
        boundary="b2",
        cursor=20,
        compact_records={"worker": "B"},
        tag_summary={},
    )

    assert ack1["target_directory"] != ack2["target_directory"]
    assert ack1["manifest_path"] != ack2["manifest_path"]
    assert ack1["generation"] == 1
    assert ack2["generation"] == 2

    # Verify both generations exist, are independently verified and intact
    gens = writer1.list_generations()
    assert len(gens) == 2
    assert gens[0]["child_mark"] == "child-A"
    assert gens[1]["child_mark"] == "child-B"


def test_in_flight_capture_corrupted_payload_rejection(tmp_path):
    """Codex-117 reproduction 1: list_generations rejects generations with tampered payloads."""
    archive = tmp_path / "archive"
    capture = InFlightCapture(archive_dir=archive, child_mark="child-1")

    ack = capture.capture_raw_generation(
        cascade_id="cascade-tamper",
        piece="p1",
        boundary="b1",
        cursor=10,
        compact_records={"legit": True},
        tag_summary={"tags": 100},
    )

    # Immediately after writing, it is clean and verified
    gens = capture.list_generations()
    assert len(gens) == 1

    # Tamper with compact_records.json
    target_dir = Path(ack["target_directory"])
    records_file = target_dir / "compact_records.json"
    records_file.write_bytes(b'{"tampered": true}')

    # Now list_generations MUST reject it as corrupted and log to noted()
    from warp2.record import swallowed
    before = swallowed.snapshot()

    gens_after = capture.list_generations()
    assert len(gens_after) == 0

    stepped = swallowed.since(before)
    assert any("list_generations" in k for k in stepped)


def test_in_flight_capture_maybe_capture_paced(tmp_path):
    """Paced capture executes only when interval elapsed or forced."""
    capture = InFlightCapture(archive_dir=tmp_path / "archive", pace_seconds=10.0)

    # First call: unforced, triggers because last_capture_time=0
    ack1 = capture.maybe_capture_paced(
        cascade_id="paced_cas",
        piece="p1",
        boundary="in_cycle_paced",
        cursor=100,
        compact_records={"val": 1},
        tag_summary={},
        force=False,
    )
    assert ack1 is not None
    assert ack1["generation"] == 1

    # Immediate second call: not forced, interval (10s) not elapsed
    ack2 = capture.maybe_capture_paced(
        cascade_id="paced_cas",
        piece="p1",
        boundary="in_cycle_paced",
        cursor=200,
        compact_records={"val": 2},
        tag_summary={},
        force=False,
    )
    assert ack2 is None

    # Third call: forced
    ack3 = capture.maybe_capture_paced(
        cascade_id="paced_cas",
        piece="p1",
        boundary="after_unexplained_look",
        cursor=300,
        compact_records={"val": 3},
        tag_summary={},
        force=True,
    )
    assert ack3 is not None
    assert ack3["generation"] == 2


def test_concept_cycle_hook_integration(tmp_path):
    """ConceptCycle._in_flight_capture_hook captures cleanly without raising."""
    from unittest.mock import MagicMock
    import torch
    from projects.behemoth_eye.eye.concept_cycle import ConceptCycle, ConceptRun

    cycle = ConceptCycle(
        adapters=MagicMock(),
        concepts=MagicMock(),
        activation=MagicMock(),
        prime=MagicMock(),
        dependencies=MagicMock(),
        settings={"activation_point": 0.5, "fire_point": 0.0},
    )
    # Inject isolated archive dir
    cycle._capture = InFlightCapture(archive_dir=tmp_path / "archive")

    run = ConceptRun()
    tags = MagicMock()
    tags.tags = []
    tags._seen = {}

    cycle._in_flight_capture_hook(run, tags, boundary="in_cycle_paced", cursor=0, force=True)

    gens = cycle._capture.list_generations()
    assert len(gens) == 1
    assert gens[0]["generation"] == 1


def test_concept_cycle_hook_captures_learning_records(tmp_path):
    """Claude-552: hook preserves actual learned records, not just scalar counts."""
    import torch
    from unittest.mock import MagicMock
    import torch
    from projects.behemoth_eye.eye.concept_cycle import ConceptCycle, ConceptRun

    cycle = ConceptCycle(
        adapters=MagicMock(),
        concepts=MagicMock(),
        activation=MagicMock(),
        prime=MagicMock(),
        dependencies=MagicMock(),
        settings={"activation_point": 0.5, "fire_point": 0.0},
    )
    # Claude-555: ConceptBook entries are ConceptPairs wrapping PopPair at .pair
    mock_normal = MagicMock()
    mock_normal.model.active_mask = torch.tensor([1.0] * 77 + [0.0] * 5)
    mock_inverse = MagicMock()
    mock_inverse.model.active_mask = torch.tensor([1.0] * 64 + [0.0] * 10)
    mock_pop_pair = MagicMock(spec=["normal", "inverse"])
    mock_pop_pair.normal = mock_normal
    mock_pop_pair.inverse = mock_inverse
    mock_concept_pair = MagicMock(spec=["name", "kind", "pair", "peek_pair"])
    mock_concept_pair.pair = mock_pop_pair
    mock_concept_pair.peek_pair = MagicMock(return_value=mock_pop_pair)
    mock_deferred_pair = MagicMock(spec=["name", "kind", "pair", "peek_pair"])
    mock_deferred_pair.peek_pair = MagicMock(return_value=None)
    cycle.concepts.pairs = {"color_red": mock_concept_pair, "shape_unknown": mock_deferred_pair}
    cycle._capture = InFlightCapture(archive_dir=tmp_path / "archive")

    run = ConceptRun()
    run.first_fired["color_red"] = 0
    run.first_fired["shape_circle"] = 1
    run.first_strength["color_red"] = 0.885
    run.together.append(["color_red", "shape_circle"])
    run.parents.append({"counts": {"child_arc": 42}})
    run.cycles.append({"cycle": 0, "activated": ["color_red"], "fired": ["color_red"], "looks": 100})

    tags = MagicMock()
    tags.tags = []
    tags._seen = {}

    cycle._in_flight_capture_hook(run, tags, boundary="in_pair_loop", cursor=100, force=True)

    gens = cycle._capture.list_generations()
    assert len(gens) == 1
    gen_dir = Path(gens[0]["dir"])

    records = json.loads((gen_dir / "compact_records.json").read_text(encoding="utf-8"))
    assert records["first_fired"]["color_red"] == 0
    assert records["first_strength"]["color_red"] == 0.885
    assert records["together"] == [["color_red", "shape_circle"]]
    assert records["parents_counts"] == [{"child_arc": 42}]
    assert len(records["cycles"]) == 1
    assert records["cycles"][0]["activated"] == ["color_red"]

    manifest = json.loads((gen_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["coverage"]["first_fired"] is True
    assert manifest["coverage"]["first_strength"] is True
    assert manifest["coverage"]["together"] is True
    assert manifest["coverage"]["parents_counts"] is True
    assert manifest["coverage"]["cycles"] is True
    assert manifest["coverage"]["node_counts"] is True
    assert manifest["coverage"]["node_counts_summary"] is True
    assert manifest["coverage"]["birth_config"] is True
    # Intention (BUILD_LOG 583, Andrew muse-470/480/540: born at one node):
    # the record must carry what the live file says, not a typed-in 77.
    from projects.behemoth_eye.eye.concept_cycle import birth_config as _live_birth
    assert records["birth_config"]["initial_active_nodes"] == _live_birth()["initial_active_nodes"]
    assert records["node_counts"]["color_red"]["normal_active_nodes"] == 77
    assert records["node_counts"]["color_red"]["inverse_active_nodes"] == 64
    assert records["node_counts_summary"]["measured_pairs"] == 1
    assert records["node_counts_summary"]["partial_pairs"] == 0
    assert records["node_counts_summary"]["deferred_pairs"] == 1
    assert records["node_counts_summary"]["unknown_pairs"] == 0
    assert records["node_counts_summary"]["total_pairs"] == 2
    assert manifest["extras"]["node_counts_summary"]["measured_pairs"] == 1
    assert manifest["extras"]["node_counts_summary"]["deferred_pairs"] == 1
    assert manifest["extras"]["node_counts_summary"]["unknown_pairs"] == 0


def test_tags_seen_by_many_pace_callback(monkeypatch):
    """Intention: a readable side reports completed batches before its final batch, independent of host memory."""
    from projects.behemoth_eye.eye import tags as tag_module
    from projects.behemoth_eye.eye.heads.shapes import Shape
    from projects.behemoth_eye.eye.ladder.looks import Look

    tags, shape = tag_module.TagLayer(), Shape(2, False)
    looks = [Look("front", 0, (0.5, 0.5), (0.1, 0.1), 0) for _ in range(4001)]
    tags.add("cat", looks[0], shape, (100, 100), 0.5, "test", 0)
    shapes = {"front": shape}
    # A controlled allowance exercises multiple real batches without relying on available RAM.
    monkeypatch.setattr(tag_module, "_looks_at_once", lambda *args: 2000)

    paced_calls = []
    def pace_cb(idx, total):
        """Intention: retain the actual completed-look offsets reported by the reader."""
        paced_calls.append((idx, total))

    tags.seen_by_many(looks, shapes, pace_callback=pace_cb)
    # 4001 looks with step 2000 triggers at idx=2000 and idx=4000
    assert len(paced_calls) == 2
    assert paced_calls[0] == (2000, 4001)
    assert paced_calls[1] == (4000, 4001)



def test_the_pace_is_the_measured_cost_over_the_share_and_nothing_is_built_before_it_is_due(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 936): no 300 s clock — the first boundary captures (nothing measured yet), then the gap is
    the capture's own cost × (1 − share)/share; `due` is asked before any record is built."""
    from warp2.work import cadence
    from types import SimpleNamespace
    from projects.behemoth_eye.eye import in_flight_capture as capture_module
    # A tiny local write can fall within one Windows monotonic-clock tick.
    measured = iter((100.0, 100.25))
    monkeypatch.setattr(capture_module, "time", SimpleNamespace(time=lambda: 1000.0, monotonic=lambda: next(measured)))
    capture = InFlightCapture(archive_dir=tmp_path / "archive")
    assert capture.pace() == 0.0 and capture.due()
    capture.maybe_capture_paced(cascade_id="c", piece="p", boundary="b", cursor=1,
                                compact_records={"a": 1}, tag_summary={"total_tags": 0, "readable_tags": 0})
    assert capture.last_capture_cost == 0.25
    share = float(cadence.SHARE)
    assert abs(capture.pace() - capture.last_capture_cost * (1.0 - share) / share) < 1e-9
    assert not capture.due() and capture.due(force=True)
    pinned = InFlightCapture(archive_dir=tmp_path / "archive2", pace_seconds=10.0)
    assert pinned.pace() == 10.0
