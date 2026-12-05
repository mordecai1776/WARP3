# WARP3/warp2/work/side/tests/test_a_raw_concept_the_master_used_is_learned_again.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_raw_concept_the_master_used_is_learned_again.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/eye.py (EyeStep._retrain_owed_raw), warp2/ask/visual.py (first_reference subjects).
#  Description:
#    A raw concept the master used is learned again from its own confirmed picture in the Eye's turn, and its
#    debt is paid; with nothing owed, nothing is looked up.
#  User intention (Andrew, muse-468): "when the master uses the subnetwork, of any kind it should retrain that
#    network".
# ============================================================================
from __future__ import annotations

from contextlib import nullcontext
from types import SimpleNamespace

from projects.behemoth_eye.eye.used_by_master import UsedByMaster


def _step_and_warp(tmp_path, owed):
    """Intention: an Eye step with a stand-in Eye that records what it learned raw."""
    from warp2.work.side.eye import EyeStep
    learned = []
    used = UsedByMaster()
    used.saw(SimpleNamespace(cycles=[{"fired": list(owed)}]))
    reader = SimpleNamespace(read=lambda path: ("data", SimpleNamespace(origin=SimpleNamespace(maker="", how=""))))
    eye = SimpleNamespace(named=lambda n: n, heads=SimpleNamespace(readers={"picture": reader},
                                                                   take=lambda kind, data, meta: data),
                          within=lambda seconds: nullcontext(),
                          learn_raw=lambda name, taken, by, seconds=0.0: learned.append(name) or
                          {"goal_before": 1.0, "goal_after": 0.5})
    warp = SimpleNamespace(used_by_master=used, owed_raw=lambda: [n for n in used.owed(list(owed))])
    step = EyeStep(SimpleNamespace(root=tmp_path, state=tmp_path, tell=lambda *a, **k: None))
    step._raw_seconds = lambda warp, left: left
    step._raw_measured = lambda seconds, knowledge: None
    return step, warp, eye, learned, used


def test_an_owed_raw_concept_is_learned_from_its_picture_and_paid(tmp_path, monkeypatch):
    step, warp, eye, learned, used = _step_and_warp(tmp_path, ["sphere front meridian"])
    # Intention (BUILD_LOG 2636): the raw concept is learned from the picture's web tags through the door now
    # (warp2/work/side/eye.py RawFromWebTags); a stand-in for it records what was learned.
    from warp2.work.side import eye as eye_step
    monkeypatch.setattr(eye_step, "RawFromWebTags", lambda state, warp, eye: SimpleNamespace(
        learn=lambda name, path, by, seconds=0.0: learned.append(name) or {"goal_before": 1.0, "goal_after": 0.5}))
    asked = []
    # Intention (BUILD_LOG 2636): one row is owed, then none - the retrain pays as many as the turn has time for
    # (BUILD_LOG 2465), so a stand-in that always has a row would be paid again until the turn's time was gone.
    rows = [{"subject": "Sphere Front Meridian", "path": "p.png"}]
    monkeypatch.setattr(step, "_owed_raw_row", lambda w: asked.append(w.owed_raw()) or (rows.pop() if rows else None))
    said = {}
    step._retrain_owed_raw(warp, eye, said, 10.0, __import__("time").monotonic())
    assert asked == [["sphere front meridian"], []], "asked once while owed, and once more to find nothing owed"
    assert learned == ["sphere front meridian"]
    assert used.owed(["sphere front meridian"]) == []
    assert said["retrained_after_master_use"]["concept"] == "sphere front meridian"


def test_nothing_owed_looks_nothing_up(tmp_path):
    step, warp, eye, learned, used = _step_and_warp(tmp_path, [])
    said = {}
    step._retrain_owed_raw(warp, eye, said, 10.0, 0.0)
    assert learned == [] and said == {}
