# WARP3/projects/behemoth_eye/eye/tests/test_practice_receipt_names_the_frozen_read.py
#
# Pathway : WARP3/projects/behemoth_eye/eye/tests/test_practice_receipt_names_the_frozen_read.py
# Uses    : eye/warp_pictures.py (EyePictures.load, prepare_practice, FROZEN_READ),
#           warp2/work/side/picture_child.py (PracticeInChild)
# Intention: BUILD_LOG 2204 (Codex 574 via Muse 2232). A practice receipt names the frozen evaluation snapshot it
#   really read - digest and path in this state folder - so a live recovery is told apart from a test passing.
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import warp_pictures
from behemoth_eye.eye.warp_eye import WarpEye
from behemoth_eye.eye.warp_pictures import EyePictures


def _loaded(tmp_path, monkeypatch, raw: bytes, module=warp_pictures):
    """Intention: a picture note naming one frozen snapshot by its WARP2 path, this folder holding its bytes
    (module: the warp_pictures the caller reads FROZEN_READ from - the warp loads it as projects.behemoth_eye...)."""
    EyePictures = module.EyePictures
    monkeypatch.setattr(module.WarpEye, "for_state", lambda *a, **kw: SimpleNamespace(save=lambda: None))
    digest = hashlib.sha256(raw).hexdigest()
    state = tmp_path / "WARP3" / "state"
    own = state / "transactions" / "painter-eval" / f"{digest}.image"
    own.parent.mkdir(parents=True)
    own.write_bytes(raw)
    note = state / "models" / "picture_eye.json"
    note.parent.mkdir(parents=True)
    old = "C:\\x\\WARP2\\state\\transactions\\painter-eval\\" + f"{digest}.image"
    note.write_text(json.dumps({"model_id": EyePictures.model_id, "state": str(state),
                                "frozen_eval": {"cat": [old]}, "painter_training_version": 2}))
    loaded = EyePictures.load(note)
    loaded.longest, loaded.size_trials, loaded.size_errors, loaded.seen = 64, {}, {}, {}
    return loaded, digest, own


def test_reading_a_frozen_snapshot_names_its_digest_and_path(tmp_path, monkeypatch):
    warp_pictures.FROZEN_READ.taken()
    loaded, digest, own = _loaded(tmp_path, monkeypatch, b"frozen bytes")
    loaded.prepare_practice([], round_no=0, subject="cat")
    loaded.prepare_practice([], round_no=1, subject="cat")
    assert warp_pictures.FROZEN_READ.taken() == [
        {"subject": "cat", "digest": digest, "path": str(own), "how": "read"}]
    assert warp_pictures.FROZEN_READ.taken() == []


def test_the_practice_receipt_carries_what_was_read(tmp_path, monkeypatch):
    from warp2.work.side import images, picture_child
    from projects.behemoth_eye.eye import warp_pictures as as_the_warp_loads_it
    as_the_warp_loads_it.FROZEN_READ.taken()
    loaded, digest, own = _loaded(tmp_path, monkeypatch, b"other frozen bytes", as_the_warp_loads_it)

    def body(self):
        """Intention: a practice body that only prepares the round, as the real one does first."""
        loaded.prepare_practice([], round_no=0, subject="cat")
        return {"said": "practised"}

    monkeypatch.setattr(images.ImagesStep, "body", body)
    monkeypatch.setattr(picture_child, "PracticeShared", lambda root, state: SimpleNamespace(
        loop=SimpleNamespace(mistakes=SimpleNamespace(notes=[], accepted=0)),
        ingestor=SimpleNamespace(visual=[])))
    said = picture_child.PracticeInChild(tmp_path, tmp_path / "WARP3" / "state", 30)()
    assert said["frozen_read"] == [{"subject": "cat", "digest": digest, "path": str(own), "how": "read"}]
