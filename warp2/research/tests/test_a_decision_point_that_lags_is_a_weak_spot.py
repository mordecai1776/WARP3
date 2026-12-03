# WARP3/warp2/research/tests/test_a_decision_point_that_lags_is_a_weak_spot.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_a_decision_point_that_lags_is_a_weak_spot.py
#  Used by   : RUN_TESTS.bat / CHECK_FIXES.bat (pytest).
#  Uses      : warp2/research/weak_spots.py, warp2/decide/ledger.py.
#  Description:
#    Open item h (2026-10-23): a decision point that has not graduated is a
#    weak spot, so self-improvement can make a project of it. A point whose
#    model has beaten its rule is not; a point with no rule to be measured
#    against is fully weak. Fails on the old weak_spots.py (no decisions()).
#  User intention (Andrew, 2026-10-16): "the self-improvement of the system
#    itself should be the thing that improves those systems."
# ============================================================================
from __future__ import annotations

from warp2.decide.ledger import DecisionLedger
from warp2.research.weak_spots import WeakSpots


def _decide(state, point, said_right, rule_right, rule=True, times=6):
    """Intention: `times` settled decisions where the model gave `said_right` and the rule `rule_right` to what happened."""
    ledger = DecisionLedger(state, point)
    for i in range(times):
        row = f"{point}{i}"
        model = {"calibrated": {"yes": said_right, "no": 1.0 - said_right}}
        ledger.asked(row, {"f": 1.0}, {"yes": rule_right, "no": 1.0 - rule_right} if rule else {}, model)
        ledger.settled(row, "yes")


def test_a_point_behind_its_rule_is_weak_and_one_ahead_is_not(tmp_path):
    """Intention: lagging point listed with weakness over a half; graduated point left out."""
    _decide(tmp_path, "lagging", said_right=0.3, rule_right=0.9)
    _decide(tmp_path, "ahead", said_right=0.95, rule_right=0.4)
    spots = WeakSpots(None, tmp_path).decisions()
    assert [s["about"] for s in spots] == ["decision:lagging"]
    assert 0.5 < spots[0]["weakness"] <= 1.0


def test_a_point_with_no_rule_can_never_graduate_so_it_is_fully_weak(tmp_path):
    """Intention: nothing to be measured against reads as weakness 1."""
    _decide(tmp_path, "unmeasured", said_right=0.9, rule_right=0.0, rule=False)
    spots = WeakSpots(None, tmp_path).decisions()
    assert spots and spots[0]["weakness"] == 1.0 and "no rule" in spots[0]["why"]


def test_decision_spots_reach_the_questions_self_improvement_reads(tmp_path):
    """Intention: questions() carries them, so make/self_improve.py can pick one."""
    _decide(tmp_path, "lagging", said_right=0.3, rule_right=0.9)

    class _NoFacts:
        """Intention: a store with no gate counts."""
        def current(self, subject=None, attr=None):
            return []

    found = WeakSpots(_NoFacts(), tmp_path).questions()
    assert any(s["about"] == "decision:lagging" for s in found)
