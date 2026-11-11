# WARP2/projects/image_video_to_blender/tests/test_a_half_written_render_is_not_taught.py
#
# ============================================================================
#  Pathway   : WARP2/projects/image_video_to_blender/tests/test_a_half_written_render_is_not_taught.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : projects/image_video_to_blender/blender_training_bridge.py,
#              bounded_run.py (stood in for), PIL.
#  Description:
#    BUILD_LOG 1054. Blender cut off mid-write leaves a 0-byte or broken
#    picture. It must not be counted as drawn (the Eye's reader cannot open
#    it, and the whole turn was lost on 2026-11-01 16:55 UTC), and it is
#    removed so nothing later trips on it. A whole picture still counts.
#  User intention (Andrew):
#    2026-09-24: the Eye "should be in the 2 blender projects as a model and
#    those should be doing random training."
# ============================================================================
from types import SimpleNamespace

from PIL import Image

from projects.image_video_to_blender import blender_training_bridge as btb
from projects.image_video_to_blender import bounded_run


def _bridge(tmp_path, monkeypatch, write):
    """Intention: a bridge whose 'Blender' is a stand-in that writes the given files."""
    fake = tmp_path / "blender.exe"
    fake.write_text("x")
    bridge = btb.BlenderTrainingBridge.__new__(btb.BlenderTrainingBridge)
    bridge.output_dir, bridge.state_dir, bridge.blender_bin = tmp_path, tmp_path, str(fake)

    def run(cmd, seconds):
        write()
        return "", False
    monkeypatch.setattr(bounded_run, "run_bounded", run)
    return bridge


def test_empty_and_broken_renders_are_not_drawn_and_are_removed(tmp_path, monkeypatch):
    """Intention: of a whole PNG, a 0-byte PNG and a cut-off PNG, only the whole one is drawn."""
    whole, empty, cut = (tmp_path / n for n in ("a.png", "b.png", "c.png"))

    def write():
        Image.new("RGB", (8, 8), (200, 0, 0)).save(whole)
        empty.write_bytes(b"")
        Image.new("RGB", (64, 64), (0, 200, 0)).save(cut)
        cut.write_bytes(cut.read_bytes()[:40])
    scenes = [SimpleNamespace(path=str(p)) for p in (whole, empty, cut)]
    import projects.image_video_to_blender.random_scene as rs
    monkeypatch.setattr(rs, "batch_script", lambda s: "")
    try:
        import image_video_to_blender.random_scene as rs2
        monkeypatch.setattr(rs2, "batch_script", lambda s: "")
    except ImportError:
        pass
    said = _bridge(tmp_path, monkeypatch, write).render_scenes(scenes, seconds=5)
    assert [s.path for s in said["rendered"]] == [str(whole)]
    assert whole.is_file() and not empty.exists() and not cut.exists()


def test_a_batch_of_only_broken_renders_says_none_came_out(tmp_path, monkeypatch):
    """Intention: when every file is broken the answer is 'no picture', so the turn is not taught garbage."""
    empty = tmp_path / "b.png"
    import projects.image_video_to_blender.random_scene as rs
    monkeypatch.setattr(rs, "batch_script", lambda s: "")
    try:
        import image_video_to_blender.random_scene as rs2
        monkeypatch.setattr(rs2, "batch_script", lambda s: "")
    except ImportError:
        pass
    said = _bridge(tmp_path, monkeypatch, lambda: empty.write_bytes(b"")).render_scenes(
        [SimpleNamespace(path=str(empty))], seconds=5)
    assert said["rendered"] == [] and said["why"].startswith("Blender wrote no picture")
