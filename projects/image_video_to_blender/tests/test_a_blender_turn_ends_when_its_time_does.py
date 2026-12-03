# WARP3/projects/image_video_to_blender/tests/test_a_blender_turn_ends_when_its_time_does.py
#
# ============================================================================
#  Pathway   : WARP3/projects/image_video_to_blender/tests/test_a_blender_turn_ends_when_its_time_does.py
#  Used by   : pytest (CHECK_FIXES.bat, RUN_TESTS.bat).
#  Uses      : projects/image_video_to_blender/random_training.py.
#  Description:
#    BUILD_LOG 931. A Blender turn whose teaching runs past its time starts no
#    new scene: at least one is taught, the rest are kept in the dataset as
#    still to learn, the Eye is saved, and the row says how many were taught,
#    with the cost per TAUGHT scene, so the next turn is sized from the truth.
#  User intention (Andrew):
#    2026-09-24: the Eye "should be in the 2 blender projects as a model and
#    those should be doing random training."
#    2026-10-25: what a run learns is kept.
# ============================================================================
import json

from projects.image_video_to_blender import random_training as rt


class _SlowEye:
    """Intention: a stand-in Eye whose every lesson costs 100 s of the turn's clock."""

    taught = []
    saved = 0
    clock = [0.0]

    def __init__(self, state):
        pass

    def guess(self, path, names):
        return ""

    def teach(self, path, name):
        _SlowEye.taught.append(path)
        _SlowEye.clock[0] += 50.0

    def save(self):
        _SlowEye.saved += 1


def _drew_all(self, scenes, seconds):
    """Intention: Blender drew every scene."""
    for scene in scenes:
        open(scene.path, "wb").write(b"png")
    return {"rendered": list(scenes), "why": ""}


def test_teaching_stops_when_the_turn_is_spent_and_the_rest_is_kept(tmp_path, monkeypatch):
    """Intention: 8 scenes at 100 s each in a 250 s turn: 3 taught, 5 kept, Eye saved, row true."""
    _SlowEye.taught, _SlowEye.saved, _SlowEye.clock = [], 0, [0.0]
    monkeypatch.setattr(rt, "BlenderEye", _SlowEye)
    monkeypatch.setattr(rt.BlenderTrainingBridge, "render_scenes", _drew_all)
    monkeypatch.setattr(rt.time, "monotonic", lambda: _SlowEye.clock[0])
    training = rt.RandomTraining(tmp_path)
    training.log.parent.mkdir(parents=True, exist_ok=True)
    with training.log.open("a") as out:
        out.write(json.dumps({"project": training.name, "seconds_each": 1.0,
                              "rendered": 4, "of": 4}) + "\n")
    row = training.turn(seconds=250.0, wait=5.0, seed=3)
    assert row["of"] == 8 and row["rendered"] == 8
    assert row["taught"] == 3
    assert len({p for p in _SlowEye.taught}) == 3
    assert _SlowEye.saved == 1
    assert row["kept_in_dataset"] == 8          # 3 missed + 5 untaught
    assert row["seconds_each"] == round(300.0 / 3, 4)
    assert len(list(training.renders.glob("*.png"))) == 8


def test_one_scene_is_always_taught_even_past_time(tmp_path, monkeypatch):
    """Intention: a turn whose render alone used the time still teaches one scene, so it is never empty."""
    _SlowEye.taught, _SlowEye.saved, _SlowEye.clock = [], 0, [0.0]
    monkeypatch.setattr(rt, "BlenderEye", _SlowEye)
    monkeypatch.setattr(rt.BlenderTrainingBridge, "render_scenes", _drew_all)
    monkeypatch.setattr(rt.time, "monotonic", lambda: _SlowEye.clock[0])
    row = rt.RandomTraining(tmp_path).turn(seconds=0.0, wait=5.0, seed=4)
    assert row["taught"] == 1 and row["rendered"] == 4 and _SlowEye.saved == 1
