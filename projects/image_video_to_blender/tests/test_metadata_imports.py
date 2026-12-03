# WARP3/projects/image_video_to_blender/tests/test_metadata_imports.py
# Pathway   : WARP3/projects/image_video_to_blender/tests/test_metadata_imports.py
# Used by   : pytest, temporary state only.
# Uses      : refine/wants.py and blender_training_bridge.py; fresh stdlib processes.
# Description: topic reads avoid compute dependencies; real bridge creation probes.
# User intention (Andrew): refine existing parts; self-tests measure/store only.
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _fresh(code: str, state: Path):
    """Intention: prove cold-import behavior without importing Torch or trainers."""
    run = subprocess.run([sys.executable, "-c", code, str(state)], cwd=ROOT,
                         capture_output=True, text=True, timeout=20)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_project_topics_do_not_import_compute_probe_or_torch(tmp_path):
    """Intention: keep all ten topics and weights without loading model libraries."""
    rows = _fresh('''
import sys, json, importlib.abc
class NoCompute(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.endswith('environment_and_compute_probe') or fullname.split('.')[0] == 'torch':
            raise AssertionError('metadata tried to import ' + fullname)
sys.meta_path.insert(0, NoCompute())
from warp2.refine.wants import Wants
from pathlib import Path
state = Path(sys.argv[1])
log = state / 'visual_learning' / 'blender_random.jsonl'
log.parent.mkdir()
log.write_text(json.dumps({'project':'image_video_to_blender', 'right_before':{'shape':0.8,'colour':0.6}}))
print(json.dumps(Wants(state).projects()))
''', tmp_path)
    assert len(rows) == 10
    assert [row[0] for row in rows] == [
        "3d object renders", "multi view 3d objects", "photogrammetry images",
        "image 3d reconstruction", "4d spatio temporal meshes", "3d motion sequences",
        "pbr material textures", "material photographs roughness metallic",
        "photogrammetry textures", "surface normal maps"]
    assert all(row[1] == 0.65 for row in rows[:6])
    assert all(row[1] == 1.0 for row in rows[6:])
    assert "still gets 30%" in rows[0][2]


@pytest.mark.parametrize("prefix", ["projects.image_video_to_blender", "image_video_to_blender"])
def test_bridge_still_detects_blender_at_construction(tmp_path, prefix):
    """Intention: defer capability detection, preserving both supported import roots."""
    result = _fresh('''
import sys, json, types, importlib
from pathlib import Path
sys.path.insert(0, str(Path.cwd() / 'projects'))
prefix = PREFIX
probe = types.ModuleType('image_video_to_blender.environment_and_compute_probe')
calls = []
probe.detect_blender = lambda: calls.append('detect') or 'test-blender.exe'
sys.modules[probe.__name__] = probe
mod = importlib.import_module(prefix + '.blender_training_bridge')
assert calls == []
bridge = mod.BlenderTrainingBridge(output_dir=Path(sys.argv[1])/'renders', state_dir=Path(sys.argv[1]))
print(json.dumps({'calls':calls,'blender':bridge.blender_bin,'made':bridge.output_dir.is_dir()}))
'''.replace("PREFIX", repr(prefix)), tmp_path)
    assert result == {"calls": ["detect"], "blender": "test-blender.exe", "made": True}
