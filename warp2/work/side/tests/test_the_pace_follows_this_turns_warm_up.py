# WARP3/warp2/work/side/tests/test_the_pace_follows_this_turns_warm_up.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_pace_follows_this_turns_warm_up.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/pace.py (Pace).
#  Description:
#    With no plain piece measured yet, the pace is this turn's own warm-up piece, not the warm-up mean over every
#    turn - so a turn whose looks got faster can see it has time for one more.
#  User intention (Andrew, 2026-12-11 11:22): "get the eye training more".
# ============================================================================
from __future__ import annotations

from warp2.work.side.pace import Pace


def test_this_turns_warm_up_comes_before_the_old_mean():
    """Intention: old warm-ups of 926 s, none plain; this turn's warm-up took 24 s - the pace is 24 s."""
    kept = {"seconds_per_clip": {"n": 0, "mean": 0.0}, "seconds_per_clip_warming": {"n": 4, "mean": 926.3}}
    pace = Pace(kept, "seconds_per_clip")
    assert pace.pace() == 926.3
    pace.measured(24.0, warming=True)
    assert pace.pace() == 24.0
    pace.measured(10.0)
    assert pace.pace() == 10.0
