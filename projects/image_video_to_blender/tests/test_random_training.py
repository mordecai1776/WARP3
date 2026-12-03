# WARP3/projects/image_video_to_blender/tests/test_random_training.py
#
# ============================================================================
#  Pathway   : WARP3/projects/image_video_to_blender/tests/test_random_training.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : projects/image_video_to_blender/random_training.py,
#              random_scene.py, projects/photogrammetry_to_blender_adoption/
#              random_materials.py.
#  Description:
#    Random scenes say what they are; a turn asks the Eye first, teaches it
#    the truth, writes down how often it was already right, sizes the next
#    batch from what this one cost, and teaches nothing Blender did not draw.
#  User intention (Andrew):
#    2026-09-24: the Eye "should be in the 2 blender projects as a model and
#    those should be doing random training."
# ============================================================================
import ast
import json

from projects.image_video_to_blender import random_training as rt
from projects.image_video_to_blender.random_scene import RandomScene, batch_script


class _Eye:
    """Intention: a stand-in Eye that knows nothing and remembers what it was taught."""

    taught = []

    def __init__(self, state):
        pass

    def guess(self, path, names):
        return ""

    def teach(self, path, name):
        _Eye.taught.append(name)

    def save(self):
        pass


def _drawn(self, scenes, seconds):
    """Intention: Blender drew every other scene."""
    out = []
    for i, scene in enumerate(scenes):
        if i % 2 == 0:
            open(scene.path, "wb").write(b"png")
            out.append(scene)
    return {"rendered": out, "why": ""}


def test_a_scene_is_the_same_from_the_same_seed_and_says_what_it_is(tmp_path):
    """Intention: a batch can be made again exactly, and its labels are what it was made of."""
    one = RandomScene(7).batch(tmp_path, 3)
    two = RandomScene(7).batch(tmp_path, 3)
    assert [s.labels for s in one] == [s.labels for s in two]
    assert one[0].labels == [one[0].shape, f"{one[0].colour} colour", f"{one[0].finish} finish"]
    ast.parse(batch_script(one))


def test_a_turn_teaches_only_what_blender_drew_and_measures_itself(tmp_path, monkeypatch):
    """Intention: the Eye is asked, then taught the truth; the turn is written down and its files let go."""
    monkeypatch.setattr(rt, "BlenderEye", _Eye)
    monkeypatch.setattr(rt.BlenderTrainingBridge, "render_scenes", _drawn)
    _Eye.taught = []
    training = rt.RandomTraining(tmp_path)
    row = training.turn(seconds=10.0, wait=5.0, seed=3)
    assert row["of"] == 4 and row["rendered"] == 2
    assert len(_Eye.taught) == 2 * len(training.questions)
    assert row["right_before"] == {"shape": 0.0, "colour": 0.0}
    logged = [json.loads(l) for l in training.log.read_text().splitlines()]
    assert logged[-1]["project"] == "image_video_to_blender"
    # Intention: the stand-in knows nothing, so every picture was missed and
    # is kept as the project's own dataset, where the dataset system reads it.
    made = [json.loads(l) for l in training.made.read_text().splitlines()]
    assert len(made) == 2 == row["kept_in_dataset"]
    assert made[0]["image"]["src"].endswith(".png") and made[0]["answer"].startswith("a ")
    from warp2.refine.rows import row_of
    assert row_of(made[0], "local")["media"]
    # Intention: the next batch is sized from what the last one cost, and
    # grows no more than double the last finished batch (batch_pace.py).
    with training.log.open("a") as out:
        out.write(json.dumps({"project": "image_video_to_blender", "seconds_each": 2.0,
                              "rendered": 8, "of": 8}) + "\n")
    assert training.how_many(20.0) == 10
    assert training.how_many(2000.0) == 16


def test_the_photogrammetry_project_asks_about_finish(tmp_path, monkeypatch):
    """Intention: same scenes, its own question."""
    from projects.photogrammetry_to_blender_adoption.random_materials import RandomMaterials
    monkeypatch.setattr(rt, "BlenderEye", _Eye)
    monkeypatch.setattr(rt.BlenderTrainingBridge, "render_scenes", _drawn)
    _Eye.taught = []
    row = RandomMaterials(tmp_path).turn(seconds=10.0, wait=5.0, seed=4)
    assert RandomMaterials.wanted and rt.RandomTraining.wanted
    assert set(row["right_before"]) == {"finish"}
    assert all(name.endswith(" finish") for name in _Eye.taught)


def test_a_picture_the_eye_already_knew_is_let_go(tmp_path, monkeypatch):
    """Intention: the project's own dataset holds only what is still worth learning."""
    class _Knows(_Eye):
        def guess(self, path, names):
            return next(n for n in names if n.split()[0] in path)

    monkeypatch.setattr(rt, "BlenderEye", _Knows)
    monkeypatch.setattr(rt.BlenderTrainingBridge, "render_scenes", _drawn)
    training = rt.RandomTraining(tmp_path)
    row = training.turn(seconds=10.0, wait=5.0, seed=3)
    assert row["kept_in_dataset"] == 0 and not training.made.exists()
    assert not list(training.renders.glob("*.png"))


def test_no_blender_picture_teaches_nothing(tmp_path, monkeypatch):
    """Intention: a batch Blender drew nothing of says why, and the Eye is not touched."""
    monkeypatch.setattr(rt, "BlenderEye", _Eye)
    monkeypatch.setattr(rt.BlenderTrainingBridge, "render_scenes",
                        lambda self, scenes, seconds: {"rendered": [], "why": "no Blender", "timed_out": False})
    _Eye.taught = []
    row = rt.RandomTraining(tmp_path).turn(seconds=10.0, wait=5.0, seed=5)
    assert row["rendered"] == 0 and row["why"] == "no Blender" and _Eye.taught == []
