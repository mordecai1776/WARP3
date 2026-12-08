# WARP3/warp2/work/side/tests/test_owed_held_debt_is_reached_when_the_turn_is_spent.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_owed_held_debt_is_reached_when_the_turn_is_spent.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/owed_held.py (OwedHeld), warp2/work/side/eye.py
#              (EyeStep._retrain_owed_held), projects/behemoth_eye/eye/used_by_master.py (UsedByMaster);
#              the stand-in Eye of test_owed_held_pairs_are_paid_in_their_own_share.py.
#  Description:
#    BUILD_LOG 2800. Measured 2026-12-08 12:42: the turn was spent before the held path ran, its share was 0 and it
#    returned without a word; and most-used-first paid "user" (owed again every turn) while 292 others waited.
#    Fails on the old code: no "retrained_held" line when the turn is spent, and the most-used pair paid first
#    even when it had been retrained many times.
#  User intention (Andrew, muse-468): "when the master uses the subnetwork, of any kind it should retrain that
#    network".
# ============================================================================
from __future__ import annotations

import time
from types import SimpleNamespace

from warp2.work.side.tests.test_owed_held_pairs_are_paid_in_their_own_share import _Eye


def test_a_spent_turn_still_pays_the_held_debt_what_the_raw_debt_took(tmp_path):
    """Intention: a spent turn still pays the held debt what the raw debt took."""
    from warp2.work.side.eye import EyeStep
    eye = _Eye(12)
    warp = SimpleNamespace(claims=lambda: {"a": 1})
    step = EyeStep(SimpleNamespace(root=tmp_path, state=tmp_path, tell=lambda *a, **k: None))
    said = {"retrained_after_master_use_each": [{"concept": "sphere", "seconds_used": 30.0}]}
    step._retrain_owed_held(warp, eye, said, 0.0, time.monotonic())
    assert said["retrained_held"]["count"] == 12
    assert said["retrained_held"]["seconds_given"] == 30.0


def test_a_spent_turn_with_no_raw_debt_still_pays_one_and_says_so(tmp_path):
    """Intention: a spent turn with no raw debt still pays one and says so."""
    from warp2.work.side.eye import EyeStep
    eye = _Eye(5)
    step = EyeStep(SimpleNamespace(root=tmp_path, state=tmp_path, tell=lambda *a, **k: None))
    said = {}
    step._retrain_owed_held(SimpleNamespace(), eye, said, 0.0, time.monotonic())
    assert said["retrained_held"]["count"] == 1


def test_the_least_retrained_is_paid_before_the_most_used():
    """Intention: the least retrained is paid before the most used."""
    from projects.behemoth_eye.eye.owed_held import OwedHeld
    eye = _Eye(5)
    eye.used_by_master.rows["w0"]["retrained"] = 7
    paid = OwedHeld(eye).pay(0.0)
    assert [p["concept"] for p in paid] == ["w1"]
