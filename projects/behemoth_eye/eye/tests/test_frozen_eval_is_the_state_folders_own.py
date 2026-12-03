# WARP3/projects/behemoth_eye/eye/tests/test_frozen_eval_is_the_state_folders_own.py
#
# Pathway : WARP3/projects/behemoth_eye/eye/tests/test_frozen_eval_is_the_state_folders_own.py
# Uses    : eye/warp_pictures.py (EyePictures.load, prepare_practice)
# Intention: BUILD_LOG 2202. After the move to WARP3 the picture note still named the frozen evaluation picture
#   by its WARP2 path; that copy is gone, so practice stopped with "snapshot is missing or corrupt" although this
#   state folder holds the same bytes. A loaded note must name this folder's own copy, and a truly missing one
#   must still stop the round.
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.warp_eye import WarpEye
from behemoth_eye.eye.warp_pictures import EyePictures


def _note(state: Path, frozen: list) -> Path:
    """Intention: a picture note in <state>/models, as the warp keeps it, naming the given frozen pictures."""
    note = state / "models" / "picture_eye.json"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(json.dumps({"model_id": EyePictures.model_id, "state": str(state),
                                "frozen_eval": {"cat": frozen}, "painter_training_version": 2}))
    return note


def test_a_frozen_picture_named_in_the_old_folder_is_read_from_this_one(tmp_path, monkeypatch):
    monkeypatch.setattr(WarpEye, "for_state", lambda *a, **kw: SimpleNamespace(save=lambda: None))
    raw = b"frozen picture bytes"
    digest = hashlib.sha256(raw).hexdigest()
    state = tmp_path / "WARP3" / "state"
    own = state / "transactions" / "painter-eval" / f"{digest}.image"
    own.parent.mkdir(parents=True)
    own.write_bytes(raw)
    old = "C:\\Users\\x\\APEX\\WARP2\\state\\transactions\\painter-eval\\" + f"{digest}.image"
    loaded = EyePictures.load(_note(state, [old]))
    assert loaded.frozen_eval == {"cat": [str(own)]}
    loaded.longest, loaded.size_trials, loaded.size_errors, loaded.seen = 64, {}, {}, {}
    plan = loaded.prepare_practice([], round_no=0, subject="cat")
    assert plan["frozen_paths"] == [str(own)]


def test_a_frozen_picture_that_is_nowhere_still_stops_the_round(tmp_path, monkeypatch):
    monkeypatch.setattr(WarpEye, "for_state", lambda *a, **kw: SimpleNamespace(save=lambda: None))
    state = tmp_path / "WARP3" / "state"
    old = "C:\\Users\\x\\APEX\\WARP2\\state\\transactions\\painter-eval\\" + "0" * 64 + ".image"
    loaded = EyePictures.load(_note(state, [old]))
    assert loaded.frozen_eval == {"cat": [old]}
    loaded.longest, loaded.size_trials, loaded.size_errors, loaded.seen = 64, {}, {}, {}
    with pytest.raises(ValueError, match="missing or corrupt"):
        loaded.prepare_practice([], round_no=0, subject="cat")
