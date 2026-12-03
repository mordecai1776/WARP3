# WARP3/projects/behemoth_eye/eye/tests/test_seen_pictures_from_another_warp_are_named_here.py
#
# Pathway : WARP3/projects/behemoth_eye/eye/tests/test_seen_pictures_from_another_warp_are_named_here.py
# Uses    : eye/warp_pictures.py (EyePictures.load, _moved_here)
# Intention: BUILD_LOG 2203. The picture note was saved again from WARP3, so its "state" says WARP3, but all 75
#   "seen" pictures still named WARP2's state folder, which is gone. A loaded note must name each seen picture under
#   this state folder when the picture is here (file or small form), and keep a picture that is nowhere as it was.
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.warp_eye import WarpEye
from behemoth_eye.eye.warp_pictures import EyePictures


def _note(state: Path, seen: list) -> Path:
    """Intention: a picture note in <state>/models saved FROM this state folder, still naming WARP2's pictures."""
    note = state / "models" / "picture_eye.json"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(json.dumps({"model_id": EyePictures.model_id, "state": str(state), "seen": {"cat": seen}}))
    return note


def test_a_seen_picture_named_under_the_old_warp_is_named_here(tmp_path, monkeypatch):
    monkeypatch.setattr(WarpEye, "for_state", lambda *a, **kw: SimpleNamespace(save=lambda: None))
    state = tmp_path / "WARP3" / "state"
    here = state / "visual_learning" / "references" / "a.jpg"
    here.parent.mkdir(parents=True)
    here.write_bytes(b"picture")
    old = "C:\\Users\\x\\APEX\\WARP2\\state\\visual_learning\\references\\a.jpg"
    loaded = EyePictures.load(_note(state, [old]))
    assert loaded.seen == {"cat": [str(here)]}


def test_a_seen_picture_that_is_nowhere_keeps_its_name(tmp_path, monkeypatch):
    monkeypatch.setattr(WarpEye, "for_state", lambda *a, **kw: SimpleNamespace(save=lambda: None))
    state = tmp_path / "WARP3" / "state"
    old = "C:\\Users\\x\\APEX\\WARP2\\state\\visual_learning\\references\\gone.jpg"
    outside = "D:\\photos\\q.jpg"
    loaded = EyePictures.load(_note(state, [old, outside]))
    assert loaded.seen == {"cat": [old, outside]}
