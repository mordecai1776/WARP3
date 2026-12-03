# WARP3/warp2/work/side/tests/test_depth_receipt_names_the_eye_home.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_depth_receipt_names_the_eye_home.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/depth_lessons.py, warp2/work/side/tests/test_depth_lessons.py (FakeHub, _init),
#              projects/behemoth_eye/eye/warp_pictures.py.
#  Description:
#    A depth turn's receipt names the Eye's home it wrote to, whether its
#    actions were saved, and the Eye's answer counts before and after the
#    turn - so depth persistence is told apart from the draw counter.
#  Asked by Codex 569 (carried by Muse 2212). BUILD_LOG 2198.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects", Path(__file__).resolve().parent):
    sys.path.insert(0, str(extra))

from test_depth_lessons import FakeHub, _init  # noqa: E402


def test_the_receipt_names_the_eye_home_and_answer_counts(tmp_path, monkeypatch):
    """Intention: after one depth turn, said["eye"] holds the home, actions_saved, and the counts before and after;
    the depth action was answered this turn, so its "times" rose by at least one, and answers.json at that home
    holds the counts said after."""
    from warp2.ask import depth_frames
    from warp2.work.side import depth_lessons
    from behemoth_eye.eye.warp_pictures import EyePictures
    hub = FakeHub()
    monkeypatch.setattr(depth_frames.HypersimFrames, "__init__", lambda self, state, get=None, fetch=None: _init(self, state, hub))
    model = EyePictures(tmp_path / "state", device="cpu")

    class Learning:
        def __init__(self, root, state):
            pass

        def _model(self):
            return model

    import warp2.ask.visual as visual
    monkeypatch.setattr(visual, "VisualLearning", Learning)
    step = depth_lessons.DepthLessonsStep(SimpleNamespace(root=ROOT, state=tmp_path / "state"))
    said = step.body()
    eye = said["eye"]
    assert eye["home"] == str(model.warp.home)
    assert eye["actions_saved"] is True
    before = eye["answers_before"].get("depth", {}).get("times", 0)
    after = eye["answers_after"]["depth"]["times"]
    assert after >= before + 1, eye
    kept = json.loads((model.warp.home / "answers.json").read_text(encoding="utf-8"))
    assert kept["depth"] == eye["answers_after"]["depth"]
