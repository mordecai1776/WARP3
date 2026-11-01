# WARP2/projects/photogrammetry_to_blender_adoption/tests/test_photogrammetry_adoption.py
#
# ============================================================================
#  Pathway   : WARP2/projects/photogrammetry_to_blender_adoption/tests/test_photogrammetry_adoption.py
#  Used by   : pytest, continuous test runner.
#  Uses      : photogrammetry_to_blender_adoption.{utils, reusable_blender_tools, validation_and_roundtrip}.
#  Description:
#    Unit tests for photogrammetry adoption into Blender workflows.
#  User intention (Andrew):
#    "All of it through automated actions we can build in" — verify that
#    reusable Blender tools, templates, coordinates, and validation pass tests.
# ============================================================================
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import pytest

from photogrammetry_to_blender_adoption import utils
from photogrammetry_to_blender_adoption.reusable_blender_tools import ReusableBlenderTools
from photogrammetry_to_blender_adoption.validation_and_roundtrip import ValidationAndRoundtrip, Reconstruction, BlenderExporter


def test_utils_coordinate_normalization():
    """Verify coordinate centering and bounds scaling."""
    vertices = [(0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (5.0, 10.0, 0.0)]
    normalized, meta = utils.normalize_coordinates(vertices)
    assert len(normalized) == 3
    assert meta["scale"] > 0
    # Center vertex should be within [-1, 1]
    for v in normalized:
        assert -1.0001 <= v[0] <= 1.0001
        assert -1.0001 <= v[1] <= 1.0001
        assert -1.0001 <= v[2] <= 1.0001


def test_utils_coverage_ratio():
    """Verify depth coverage calculation."""
    depths = [0.5, 1.2, 0.0, 0.8, -0.1]
    ratio = utils.compute_coverage_ratio(depths, valid_threshold=0.01)
    assert ratio == pytest.approx(0.6, abs=1e-3)


def test_reusable_blender_tools_scene_template():
    """Verify scene template configuration generation."""
    tools = ReusableBlenderTools(scene_name="TestScene")
    config = tools.create_scene_template(resolution_x=1280, resolution_y=720)
    assert config["scene_name"] == "TestScene"
    assert config["resolution"] == (1280, 720)
    assert config["render_engine"] == "CYCLES"


def test_reusable_blender_tools_export_rules(tmp_path):
    """Verify export rule mapping for multiple formats."""
    tools = ReusableBlenderTools()
    rules = tools.define_export_rules(output_dir=tmp_path, base_name="test_mesh")
    assert "formats" in rules
    assert "glb" in rules["formats"]
    assert "obj" in rules["formats"]
    assert "blend" in rules["formats"]
    assert rules["formats"]["glb"]["export_format"] == "GLB"


def test_reusable_blender_tools_operator_spec():
    """Verify operator specification contract."""
    tools = ReusableBlenderTools()
    spec = tools.create_blender_operator("import_batch", "Import Batch", "Import photogrammetry files")
    assert spec["bl_idname"] == "wm.import_batch"
    assert spec["bl_label"] == "Import Batch"


def test_validation_and_roundtrip_execution():
    """Verify roundtrip and validation logic with mock data."""
    recon = Reconstruction(data={"meshes": [{"id": 1}], "cameras": [{"id": "c1"}]})
    exporter = BlenderExporter()
    vr = ValidationAndRoundtrip(recon, exporter)
    assert vr.reconstruction.get_data()["meshes"][0]["id"] == 1
    vr.validate("mock_blender_output")
    assert exporter.last_export == "temp_reconstruction.obj"
