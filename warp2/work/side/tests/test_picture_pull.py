# WARP3/warp2/work/side/tests/test_picture_pull.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_picture_pull.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/picture_pull.py, warp2/work/lanes.py (WEB_STEPS),
#              warp2/ask/picture_datasets.py (stood in), warp2/ask/visual.py.
#  Description:
#    The web lane owns the pull; with nothing asked it pulls nothing; with a
#    picture asked it merges the pulled references into the ledger, keeping
#    what was already there.
#  User intention (Andrew, 2026-10-03): "can we speed that up".
# ============================================================================
from __future__ import annotations

import json
from types import SimpleNamespace

from warp2.work.lanes import WEB_STEPS
from warp2.work.side.picture_pull import PicturePullStep


def _shared(tmp_path):
    told = []
    return SimpleNamespace(root=tmp_path, state=tmp_path, loop=SimpleNamespace(), tell=told.append), told


def test_the_web_lane_owns_it():
    assert "pull_pictures" in WEB_STEPS and PicturePullStep.verb == "pull_pictures"


def test_nothing_asked_pulls_nothing(tmp_path, monkeypatch):
    shared, _ = _shared(tmp_path)
    monkeypatch.setattr(PicturePullStep, "subjects", lambda self: [])
    assert PicturePullStep(shared).body() == {"pulled": 0, "why": "no picture is asked for"}


def test_pulled_pictures_are_merged_into_the_ledger(tmp_path, monkeypatch):
    shared, told = _shared(tmp_path)
    monkeypatch.setattr(PicturePullStep, "subjects", lambda self: ["cat"])
    from warp2.ask import picture_datasets

    def pull(self, subject, data, round_no=0, check=None):
        data["references"]["new cat"] = {"id": "new cat", "subject": "cat"}
        data["references"]["new dog"] = {"id": "new dog", "subject": "dog"}
        return {"dataset": "pets", "added": 1, "others": {"dog": 1}}
    monkeypatch.setattr(picture_datasets.PictureDatasets, "pull", pull)
    from warp2.ask.visual import VisualLearning
    learning = VisualLearning(tmp_path, tmp_path)
    learning.path.parent.mkdir(parents=True, exist_ok=True)
    learning.path.write_text(json.dumps({"references": {"old": {"id": "old", "subject": "cat"}},
                                         "attempts": {}, "subjects": {}, "last_practice": 0}), encoding="utf-8")
    said = PicturePullStep(shared).body()
    assert said["pulled"] == 1 and said["others"] == 1
    kept = json.loads(learning.path.read_text(encoding="utf-8"))["references"]
    assert set(kept) == {"old", "new cat", "new dog"} and told and "cat 1 from pets" in told[0]


def test_a_dataset_picture_not_yet_read_has_no_reader_score():
    """Intention (2026-10-03): 0.0 for "not read" made dataset pictures weigh a third of a web picture."""
    from warp2.ask.picture_datasets import unread_scores_cleared
    refs = {"a": {"confirmed_by": "dataset:pets", "reader_verdict": "unread", "reader_score": 0.0},
            "b": {"confirmed_by": "dataset:pets", "reader_verdict": "verified", "reader_score": 0.0},
            "c": {"confirmed_by": "user", "reader_verdict": "unread", "reader_score": 0.0}}
    assert unread_scores_cleared(refs) == 1 and "reader_score" not in refs["a"]
    assert refs["b"]["reader_score"] == 0.0 and refs["c"]["reader_score"] == 0.0


def test_more_pages_are_pulled_for_as_long_as_the_lane_spent_elsewhere(tmp_path, monkeypatch):
    """Intention (Andrew, 2026-10-03: "then lets get them done")."""
    import time
    shared, told = _shared(tmp_path)
    monkeypatch.setattr(PicturePullStep, "subjects", lambda self: ["cat"])
    from warp2.ask import picture_datasets
    calls = []

    def pull(self, subject, data, round_no=0, check=None):
        calls.append(1)
        time.sleep(0.01)
        data["references"][f"cat {len(calls)}"] = {"id": f"cat {len(calls)}", "subject": "cat"}
        return {"dataset": "pets", "added": 1, "others": {}}
    monkeypatch.setattr(picture_datasets.PictureDatasets, "pull", pull)
    step = PicturePullStep(shared)
    step._mark_path().parent.mkdir(parents=True, exist_ok=True)
    step._mark_path().write_text(f"{time.time() - 2.0:.3f}", encoding="utf-8")
    from warp2.work.cadence import SHARE
    allowed = step._share()
    assert abs(allowed - 2.0 * SHARE / (1 - SHARE)) < 0.05, "the cadence's share of the wait, not the whole wait"
    began = time.monotonic()
    said = step.body()
    assert said["pulled"] == len(calls) > 1 and said["by_subject"]["cat"]["pages"] == len(calls)
    assert time.monotonic() - began < allowed + 0.1, "the turn keeps to its share"
    assert step._share() < 0.01  # marked when it finished
