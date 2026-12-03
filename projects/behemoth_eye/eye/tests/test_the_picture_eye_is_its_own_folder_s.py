# WARP3/projects/behemoth_eye/eye/tests/test_the_picture_eye_is_its_own_folder_s.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_picture_eye_is_its_own_folder_s.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/warp_pictures.py (EyePictures.load, _moved_here).
#  Description:
#    The picture Eye loaded from a note is the Eye of the state folder the note is in, not of the folder the note
#    was saved from (after the move to WARP3 the note still named WARP2\state, and the picture steps taught an Eye
#    made there). Pictures named under the old folder are named under this one when they are here.
#  User intention (Andrew, 2026-11-23): "so you left out shit".
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.warp_pictures import EyePictures, _moved_here  # noqa: E402


def test_a_note_saved_elsewhere_loads_this_folder_s_eye(tmp_path):
    state = tmp_path / "WARP3" / "state"
    (state / "models").mkdir(parents=True)
    (state / "refs").mkdir()
    (state / "refs" / "a.png").write_bytes(b"x")
    old = str(tmp_path / "WARP2" / "state")
    note = state / "models" / "picture_eye.json"
    note.write_text(json.dumps({"model_id": EyePictures.model_id, "longest": 16, "state": old,
                                "seen": {"cat": [old + "/refs/a.png", old + "/refs/gone.png"]}}), encoding="utf-8")
    made = EyePictures.load(note)
    assert Path(made.state) == state
    assert made.warp.home == state / "models" / "eye"
    assert made.seen["cat"] == [str(state / "refs" / "a.png"), old + "/refs/gone.png"]
    assert not (tmp_path / "WARP2").exists()


def test_a_windows_path_under_the_old_folder_is_moved_here(tmp_path):
    (tmp_path / "references").mkdir()
    (tmp_path / "references" / "b.jpg").write_bytes(b"x")
    said = _moved_here(r"C:\APEX\WARP2\state\references\b.jpg", r"C:\APEX\WARP2\state", tmp_path)
    assert said == str(tmp_path / "references" / "b.jpg")
    assert _moved_here(r"D:\else\c.jpg", r"C:\APEX\WARP2\state", tmp_path) == r"D:\else\c.jpg"
