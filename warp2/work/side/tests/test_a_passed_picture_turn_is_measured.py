# WARP2/warp2/work/side/tests/test_a_passed_picture_turn_is_measured.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_a_passed_picture_turn_is_measured.py
#  Used by   : pytest (and the plain runner on the VM).
#  Uses      : warp2/work/side/asked.py (AskedImageStep, reader_rise),
#              warp2/work/side/progress.py (turn_progress).
#  Description:
#    A picture turn that ended "ok" is measured by how much the readers'
#    score for that ask rose since its last round — before this, every "ok"
#    measured nothing and only failures reached the record (BUILD_LOG 297).
#  User intention (Andrew, 2026-10-16): "get everything in working order";
#    and the direction packet: everything is a temperature measured against
#    its own history.
# ============================================================================
from __future__ import annotations

from warp2.work.side import progress
from warp2.work.side.asked import AskedImageStep, reader_rise


def _step():
    """Intention: the step's hooks only, without a loop behind it."""
    return AskedImageStep.__new__(AskedImageStep)


def test_an_ok_round_that_raised_the_score_is_progress():
    """Intention: the fix — 40% then 55% is a rise of 0.15; the old code measured None."""
    done = {"outcome": "ok", "value": {"reader_before": 40, "reader_now": 55, "done": False}}
    gain, _level = progress.turn_progress(_step(), done, None)
    assert gain is not None and abs(gain - 0.15) < 1e-9


def test_a_drop_is_no_rise_and_a_failure_still_gains_nothing():
    """Intention: a lower score counts as no rise; a failed turn stays 0, as before."""
    assert reader_rise({"reader_before": 60, "reader_now": 30}) == 0.0
    gain, _ = progress.turn_progress(_step(), {"outcome": "failed", "value": {}}, None)
    assert gain == 0.0


def test_an_unscored_or_first_round_measures_nothing():
    """Intention: no reader score, or no score before it, is not a measurement (never 0)."""
    assert reader_rise({"reader_before": None, "reader_now": 50}) is None
    assert reader_rise({"reader_before": 50, "reader_now": None}) is None
    assert reader_rise({"part": True}) is None and reader_rise(None) is None
    gain, _ = progress.turn_progress(_step(), {"outcome": "ok", "value": {"part": True}}, None)
    assert gain is None
