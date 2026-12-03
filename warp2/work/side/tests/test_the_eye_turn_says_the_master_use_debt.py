# WARP3/warp2/work/side/tests/test_the_eye_turn_says_the_master_use_debt.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_eye_turn_says_the_master_use_debt.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye.py (EyeStep._owed_count, EyeStep._owed_said),
#              projects/behemoth_eye/eye/used_by_master.py (UsedByMaster).
#  Description:
#    Each Eye turn's line says how many networks the master used were owed a
#    retrain before and after it, and how many it paid - so whether the debt
#    is paid down is seen turn by turn (BUILD_LOG 2318). A missing book reads
#    "unavailable", never zero (Codex 640, BUILD_LOG 2319).
#  User intention (Andrew, muse-468): "when the master uses the subnetwork,
#    of any kind it should retrain that network".
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from projects.behemoth_eye.eye.used_by_master import UsedByMaster


def test_the_turn_says_owed_before_after_and_paid(tmp_path):
    from warp2.work.side.eye import EyeStep
    used = UsedByMaster()
    used.saw(SimpleNamespace(cycles=[{"fired": ["a", "b", "c"]}]))
    warp = SimpleNamespace(used_by_master=used)
    step = EyeStep(SimpleNamespace(root=tmp_path, state=tmp_path, tell=lambda *a, **k: None))
    before = step._owed_count(warp)
    used.paid("a")
    used.paid("b")
    said = step._owed_said(warp, before, {"raw": None})
    assert said["owed_retrains"] == {"owed_before": 3, "owed_after": 1, "paid_this_turn": 2,
                                     "record": {"before": "read", "after": "read"}}
    assert said["raw"] is None


def test_no_record_is_unavailable_not_zero(tmp_path):
    """Codex 640 (BUILD_LOG 2319): a missing used_by_master book is not read as an empty one."""
    from warp2.work.side.eye import EyeStep
    assert EyeStep._owed_count(SimpleNamespace()) == {"owed": None, "retrained": None, "record": "unavailable"}
    step = EyeStep(SimpleNamespace(root=tmp_path, state=tmp_path, tell=lambda *a, **k: None))
    said = step._owed_said(SimpleNamespace(), step._owed_count(SimpleNamespace()), {})
    assert said["owed_retrains"]["paid_this_turn"] is None
    assert said["owed_retrains"]["record"] == {"before": "unavailable", "after": "unavailable"}


def test_a_record_that_says_empty_is_seen_as_empty(tmp_path):
    from warp2.work.side.eye import EyeStep
    assert EyeStep._owed_count(SimpleNamespace(used_by_master=UsedByMaster())) == {
        "owed": 0, "retrained": 0, "record": "empty"}
