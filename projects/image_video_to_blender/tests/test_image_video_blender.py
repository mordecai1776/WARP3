# WARP2/projects/image_video_to_blender/tests/test_image_video_blender.py
#
# ============================================================================
#  Pathway   : WARP2/projects/image_video_to_blender/tests/test_image_video_blender.py
#  Used by   : pytest, continuous test runner.
#  Uses      : image_video_to_blender.{reconstruction_modes, material_generation,
#              interstellar_observation_research, environment_and_compute_probe,
#              export_and_delivery, blender_training_bridge}.
#  Description:
#    Unit tests for image_video_to_blender pipeline components.
#  User intention (Andrew):
#    Verify that reconstruction modes, PBR materials, deep-space reconstruction,
#    environment probe, export delivery, and Eye training bridge pass tests.
# ============================================================================
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import pytest

from image_video_to_blender import environment_and_compute_probe
from image_video_to_blender.reconstruction_modes import ReconstructionModes
from image_video_to_blender.material_generation import MaterialGeneration, PBRMaterialChannels
from image_video_to_blender.interstellar_observation_research import (
    InterstellarObservationResearch,
    ObservationRecord,
)
from image_video_to_blender.export_and_delivery import ExportAndDelivery
from image_video_to_blender.blender_training_bridge import BlenderTrainingBridge
from image_video_to_blender.random_scene import RandomScene, TemporalScene, batch_temporal_script


def test_environment_and_compute_probe():
    """Verify probe detects environment, Blender, and storage correctly."""
    probe = environment_and_compute_probe.main()
    assert "Blender" in probe
    assert "Platform" in probe
    assert "Degraded Execution Paths" in probe
    # Blender should be found on this machine
    assert probe["Blender"] is not None
    assert "blender.exe" in probe["Blender"].lower()


def test_reconstruction_modes_monocular(tmp_path):
    """Verify monocular single-image fallback with bounded confidence."""
    modes = ReconstructionModes(output_dir=tmp_path)
    sample_img = tmp_path / "sample.jpg"
    sample_img.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 100)  # mock jpeg header

    res = modes.reconstruct_single_image_monocular(sample_img)
    assert res.mode == "single_image_monocular"
    assert 0.0 < res.confidence <= 0.40
    assert res.mesh_points > 0


def test_reconstruction_modes_multi_image(tmp_path):
    """Verify multi-image reconstruction mode requirements."""
    modes = ReconstructionModes(output_dir=tmp_path)
    img1 = tmp_path / "view1.png"
    img2 = tmp_path / "view2.png"
    img1.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    img2.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)

    res = modes.reconstruct_multi_image([img1, img2])
    assert res.mode == "multi_image_photogrammetry"
    assert res.confidence >= 0.50
    assert res.camera_count == 2


def test_material_generation_pbr_spec(tmp_path):
    """Verify PBR node tree specification and manifest export."""
    gen = MaterialGeneration("Test_Material")
    channels = PBRMaterialChannels(
        name="Test_Rock",
        albedo_path=tmp_path / "albedo.png",
        roughness_path=tmp_path / "roughness.png",
        base_roughness=0.65,
    )
    spec = gen.build_pbr_node_graph(channels)
    assert spec["material_name"] == "Test_Rock"
    assert "Principled BSDF" in spec["shader"]

    manifest_path = gen.export_material_manifest(spec, tmp_path / "material.json")
    assert Path(manifest_path).is_file()


def test_interstellar_observation_research():
    """Verify deep-space sparse reconstruction, visual hull, and tumbling analysis."""
    research = InterstellarObservationResearch("Oumuamua_Analogue")
    obs1 = ObservationRecord("ep1", "2026-09-20T12:00:00Z", (0, 0, 100), (1, 0, 0), 45.0, 10.0, [(0, 0), (1, 1)])
    obs2 = ObservationRecord("ep2", "2026-09-21T12:00:00Z", (100, 0, 0), (0, 1, 0), 60.0, 12.0, [(0, 0), (2, 2)])
    research.add_observation(obs1)
    research.add_observation(obs2)

    hull = research.compute_visual_hull(grid_bounds=500.0)
    assert hull["silhouette_epochs_used"] == 2
    assert hull["hull_confidence"] > 0

    spin = research.estimate_spin_and_tumbling([(0.0, 14.2), (3600.0, 15.6), (7200.0, 14.1), (10800.0, 15.5)])
    assert spin["rotation_period_hours"] is not None

    summary = research.synthesize_provenance_and_uncertainty(hull, {"spc_confidence": 0.6}, spin)
    assert summary["overall_reconstruction_confidence"] > 0


def test_export_and_delivery(tmp_path):
    """Verify export packaging and delivery report generation."""
    input_file = tmp_path / "model.obj"
    input_file.write_text("# mock obj", encoding="utf-8")
    out_dir = tmp_path / "delivery"

    delivery = ExportAndDelivery(input_file, out_dir)
    res = delivery.run_all()
    assert res["delivery_status"] == "success"
    assert (out_dir / "delivery_report.txt").is_file()


def test_blender_training_bridge_dispatch(tmp_path):
    """Verify training bridge generates render pair and dispatches to training block."""
    bridge = BlenderTrainingBridge(output_dir=tmp_path, state_dir=tmp_path)
    render_file = bridge.generate_synthetic_3d_render("cube", resolution=64)
    assert render_file.is_file()
    assert render_file.stat().st_size > 0

    batch = [{
        "object_name": "cube",
        "image_path": str(render_file),
        "azimuth": 45.0,
        "elevation": 30.0,
        "tags": ["3d_render", "cube"],
        "score": 0.95,
    }]
    dispatch_res = bridge.dispatch_to_eye_and_trainer(batch)
    assert dispatch_res["status"] == "success"
    assert dispatch_res["dispatched_to_visual_learning"] == 1


def test_reconstruction_modes_4d_spatiotemporal(tmp_path):
    """Verify 4D spatio-temporal (3D + time) dynamic reconstruction mode."""
    modes = ReconstructionModes(output_dir=tmp_path)
    f1 = tmp_path / "frame_00.png"
    f2 = tmp_path / "frame_01.png"
    f3 = tmp_path / "frame_02.png"
    for f in (f1, f2, f3):
        f.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 40)

    res = modes.reconstruct_4d_spatiotemporal([f1, f2, f3], duration_seconds=1.5)
    assert res.mode == "4d_spatiotemporal"
    assert res.confidence >= 0.65
    assert res.camera_count == 3
    assert res.metadata["temporal_frames"] == 3
    assert res.metadata["spatiotemporal_dimension"] == "4D (x, y, z, t)"

    # Also test selection with temporal flag
    selected = modes.select_best_mode([f1, f2, f3], temporal=True)
    assert selected.mode == "4d_spatiotemporal"


def test_temporal_scene_batch_script(tmp_path):
    """Verify 4D temporal scene generation and Blender animation batch scripting."""
    generator = RandomScene(seed=777)
    temporal_batch = generator.batch_temporal(tmp_path, count=2, time_steps=4)
    assert len(temporal_batch) == 2
    scene0 = temporal_batch[0]
    assert isinstance(scene0, TemporalScene)
    assert scene0.time_steps == 4
    assert len(scene0.frame_paths) == 4
    assert len(scene0.spin_velocity) == 3
    assert len(scene0.drift_velocity) == 3

    script = batch_temporal_script(temporal_batch, resolution=128)
    assert "render_time_sequence" in script
    assert "bpy.ops.render.render" in script
    assert "shape.rotation_euler" in script
    assert "shape.location" in script

