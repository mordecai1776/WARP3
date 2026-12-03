# WARP3/projects/behemoth_eye/eye/tests/test_a_flat_part_is_tried_again.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_flat_part_is_tried_again.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/pace.py (Pace).
#  Description:
#    A part whose training showed no gain rests, and is tried again: after one
#    turn, then two, four, ... while it stays flat, and at once again on its
#    usual turns when it gains. It is never shut out for good.
#  User intention (Andrew, 2026-09-23): training must not stop until it
#    passes. 2026-10-09, "ok lets get it done" — fix 4.8 of
#    claude/warp2_fix_plan_2026_10_09.md (check C3: once a part showed no
#    gain twice it was never trained again). Method: learning progress with
#    exploration (Graves et al. 2017); backoff as RFC 6298.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.pace import Pace  # noqa: E402


def _turns(pace, turns):
    """Intention: which of the next `turns` turns the part is tried on, staying flat each time."""
    tried = []
    for turn in range(turns):
        if pace.due():
            tried.append(turn)
            pace.add(0.0, 1.0, 4)
        else:
            pace.wait()
    return tried


def test_a_flat_part_rests_longer_each_time_but_is_always_tried_again():
    """Intention: tried, then after 1, 2, 4, 8 turns — never never."""
    pace = Pace()
    tried = _turns(pace, 40)
    assert tried[:2] == [0, 1]  # unmeasured: tried
    gaps = [b - a for a, b in zip(tried[1:], tried[2:])]
    assert gaps[:4] == [2, 3, 5, 9] and len(tried) > 5


def test_a_gain_ends_the_rest():
    """Intention: a part that gains is due on every turn again."""
    pace = Pace()
    _turns(pace, 10)
    while not pace.due():
        pace.wait()
    pace.add(5.0, 1.0, 4)
    pace.add(5.0, 1.0, 4)
    assert pace.rest == 0 and pace.due()


def test_the_rest_is_kept_with_the_part():
    """Intention: saved and read back with the part, so a restart does not reset it."""
    pace, known = Pace(), {}
    _turns(pace, 6)
    pace.into(known)
    again = Pace.of(known)
    assert (again.rest, again.waited) == (pace.rest, pace.waited)
