# WARP3/warp2/work/side/tests/test_blender_step.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_blender_step.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/blender.py, warp2/work/side/blender_child.py.
#  Description:
#    The Blender turn is handed to a child process, carries only paths and its
#    time across, and runs the same body there; the projects take turns.
#    Rendered scenes and completed teaching are reported as separate counts.
#  User intention (Andrew): long waits must not hold the warp (check R1,
#    2026-10-09: one render held the runner about 10 hours).
# ============================================================================
from __future__ import annotations

import json
import pickle
from types import SimpleNamespace

from projects.image_video_to_blender import random_training as rt
from warp2.work.side import blender
from warp2.work.side.blender_child import BlenderInChild


def _turn(self, seconds, wait, seed):
    """Intention: a stand-in turn that rendered two scenes."""
    return {"project": self.name, "rendered": 2, "of": 2, "right_before": {"shape": 0.5}}


def test_the_turn_goes_to_a_child_with_only_paths_and_its_time(tmp_path, monkeypatch):
    monkeypatch.delenv("WARP3_BLENDER_INLINE", raising=False)
    step = blender.BlenderStep(SimpleNamespace(root=tmp_path, state=tmp_path / "state", tell=lambda *a, **k: None))
    body = step.child()
    assert isinstance(body, BlenderInChild)
    assert pickle.loads(pickle.dumps(body)).state == str(tmp_path / "state")


def test_the_child_body_is_the_same_turn_and_the_projects_take_turns(tmp_path, monkeypatch):
    monkeypatch.setattr(rt.RandomTraining, "turn", _turn)
    told = []
    monkeypatch.setattr("warp2.work.side.asked_child.ChildShared.tell", lambda self, said, **f: told.append(said))
    first = BlenderInChild(tmp_path, tmp_path, 10.0)()
    second = BlenderInChild(tmp_path, tmp_path, 10.0)()
    assert first["in_child"] and first["project"] != second["project"]
    assert "2 of 2 scenes" in told[0]
    place = json.loads((tmp_path / "visual_learning" / "blender_turn.json").read_text())
    assert place["at"] == 0


def test_no_state_runs_it_here(tmp_path, monkeypatch):
    step = blender.BlenderStep(SimpleNamespace(root=tmp_path, state=None, tell=lambda *a, **k: None))
    assert step.child() is None
    monkeypatch.setenv("WARP3_BLENDER_INLINE", "1")
    step = blender.BlenderStep(SimpleNamespace(root=tmp_path, state=tmp_path, tell=lambda *a, **k: None))
    assert step.child() is None


def test_rendered_scenes_are_not_reported_as_taught(tmp_path, monkeypatch):
    """A partial teaching turn reports the actual lesson count in text and metadata."""
    def partial(self, seconds, wait, seed):
        """Represent the observed three rendered scenes but only one taught."""
        return {"project": self.name, "rendered": 3, "of": 3, "taught": 1,
                "kept_in_dataset": 3, "right_before": {"shape": 0.0}}

    monkeypatch.setattr(rt.RandomTraining, "turn", partial)
    told = []
    shared = SimpleNamespace(state=tmp_path, tell=lambda text, **fields: told.append((text, fields)))
    row = blender.blender_turn(shared, 10.0)
    text, fields = told[0]
    assert row["taught"] == 1
    assert "3 of 3 scenes rendered" in text
    assert "1 taught" in text
    assert fields["taught"] == 1
