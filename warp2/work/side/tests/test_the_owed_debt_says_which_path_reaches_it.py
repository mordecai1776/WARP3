# WARP3/warp2/work/side/tests/test_the_owed_debt_says_which_path_reaches_it.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_owed_debt_says_which_path_reaches_it.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/owed_reach.py (OwedReach), warp2/work/side/eye.py (EyeStep._owed_said),
#              projects/behemoth_eye/eye/used_by_master.py (UsedByMaster).
#  Description:
#    The Eye turn's line says, for every network the master used and is owed a retrain, which pay path can reach
#    it - a part's class, a held token with a kept piece, a confirmed picture - or none (BUILD_LOG 2797). Fails on
#    the old code: the line had no "reach".
#  User intention (Andrew, muse-468): "when the master uses the subnetwork, of any kind it should retrain that
#    network".
# ============================================================================
from __future__ import annotations

import json
from types import SimpleNamespace

from projects.behemoth_eye.eye.used_by_master import UsedByMaster


def _warp():
    """Intention: an Eye with one network for each path, and two no path reaches (one used more)."""
    used = UsedByMaster()
    used.saw(SimpleNamespace(cycles=[{"fired": ["cat", "user", "car", "Hey", "hidden 2", "old"]}]))
    used.saw(SimpleNamespace(cycles=[{"fired": ["hidden 2"]}]))
    pairs = {"cat": SimpleNamespace(kind="concept", holds={}),
             "user": SimpleNamespace(kind="synthetic", holds={"user": 1}),
             "car": SimpleNamespace(kind="concept", holds={}),
             "Hey": SimpleNamespace(kind="synthetic", holds={}),
             "hidden 2": SimpleNamespace(kind="hidden", holds={})}
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs=pairs), token_pieces={"user": object()})
    return SimpleNamespace(used_by_master=used, eye=eye, parts={"pictures": {"classes": ["cat"]}})


def test_each_owed_network_is_counted_by_the_path_that_reaches_it():
    """Intention: each owed network is counted by the path that reaches it."""
    from warp2.work.side.owed_reach import OwedReach
    said = OwedReach(_warp(), {"Car"}).count()
    assert said == {"parts": 1, "held": 1, "raw_picture": 1, "none": 2, "gone": 1,
                    "none_kinds": {"synthetic": 1, "hidden": 1}, "none_most_used": ["hidden 2", "Hey"]}


def test_the_turn_line_carries_the_reach(tmp_path):
    """Intention: the turn line carries the reach."""
    from warp2.work.side.eye import EyeStep
    (tmp_path / "visual_learning").mkdir()
    warp = _warp()
    step = EyeStep(SimpleNamespace(root=tmp_path, state=tmp_path, tell=lambda *a, **k: None))
    before = step._owed_count(warp)
    said = step._owed_said(warp, before, {})
    reach = said["owed_retrains"]["reach"]
    assert reach.get("error") is None, reach
    assert reach["none"] + reach["raw_picture"] == 3 and reach["held"] == 1 and reach["parts"] == 1
