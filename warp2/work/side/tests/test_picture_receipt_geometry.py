# WARP3/warp2/work/side/tests/test_picture_receipt_geometry.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_picture_receipt_geometry.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : Eye picture_observation, painter, picture_child.
#  Description:
#    receipt dimensions come from actual painter calls, not reference files.
#  User intention: comparable measured image work; codex-479.
# ============================================================================
import json
import types


def test_painter_calls_keep_actual_dimensions_and_loaded_code(monkeypatch):
    from projects.behemoth_eye.eye import painter
    from projects.behemoth_eye.eye.picture_observation import PictureObservation
    monkeypatch.setattr(painter, "looks_by_level", lambda size: [])
    model = painter.Painter.__new__(painter.Painter)
    model.channels = 3
    with PictureObservation() as observation:
        model._lessons("cat", None, (7, 11), None)
        output = model.paint("cat", 3, 5)
    assert output.shape == (3, 5, 3)
    rows = observation.kept()["canvases"]
    assert {(r["kind"], r["height"], r["width"]) for r in rows} == {("training", 7, 11), ("output", 3, 5)}
    assert all(len(r["painter_code_sha256"]) == 64 and len(r["glimpse_code_sha256"]) == 64 for r in rows)
    assert observation.kept()["identity_kind"] == "executed_module_code_sha256"
    json.dumps(observation.kept())


def test_child_attaches_only_its_own_observations(tmp_path, monkeypatch):
    from warp2.work.side import picture_child
    from warp2.work.side.images import ImagesStep
    from projects.behemoth_eye.eye.picture_observation import note_canvas
    def body(self):
        note_canvas("training", (13, 17), "painter-loaded", "glimpse-loaded")
        return {"subject": "cat"}
    monkeypatch.setattr(ImagesStep, "body", body)
    monkeypatch.setattr(picture_child, "PracticeShared", lambda *args: types.SimpleNamespace(
        loop=types.SimpleNamespace(mistakes=types.SimpleNamespace(notes=[], accepted=0)),
        ingestor=types.SimpleNamespace(visual=[])))
    first = picture_child.PracticeInChild(tmp_path, tmp_path, 1)()
    assert first["picture_observation"]["canvases"] == [{
        "kind":"training", "height":13, "width":17,
        "painter_code_sha256":"painter-loaded", "glimpse_code_sha256":"glimpse-loaded"}]
    monkeypatch.setattr(ImagesStep, "body", lambda self: {})
    second = picture_child.PracticeInChild(tmp_path, tmp_path, 1)()
    assert second["picture_observation"]["canvases"] == []
