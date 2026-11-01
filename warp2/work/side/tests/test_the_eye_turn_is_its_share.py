# WARP2/warp2/work/side/tests/test_the_eye_turn_is_its_share.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_eye_turn_is_its_share.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/eye.py (EyeStep._earned),
#              warp2/work/side/turns.py (SideTurns._run gives each step its share).
#  Description:
#    The Eye's training turn is its share of the time since its last turn —
#    not all of it — so a small share no longer makes each turn longer than
#    the last (60 s, then 1,140 s, then 21,660 s).
#  User intention (Andrew, 2026-09-20): "we just need to have it go on for
#    less time". 2026-10-09, "ok lets get it done" — fix 4.9 of
#    claude/warp2_fix_plan_2026_10_09.md (checks C6, C7).
# ============================================================================
from __future__ import annotations

import time
from types import SimpleNamespace

from warp2.work.side.eye import EyeStep


def _step(share):
    """Intention: an Eye step whose last turn ended 1,000 seconds ago."""
    step = EyeStep.__new__(EyeStep)
    step.shared = SimpleNamespace(state=".")
    step._since = time.monotonic() - 1000.0
    step.share = share
    return step


def test_the_turn_is_the_share_of_the_time_since():
    """Intention: at a share of 0.05, about 50 seconds of the 1,000."""
    assert 45.0 < _step(0.05)._earned() < 55.0


def test_turns_settle_instead_of_growing():
    """Intention: check C7 — the cadence spaces turns by turn / share; each next turn is read from that gap."""
    share, turns = 0.05, [60.0]
    for _ in range(4):
        step = _step(share)
        step._since = time.monotonic() - turns[-1] / share
        turns.append(step._earned())
    assert max(turns) < 1.1 * turns[0]


def test_a_turn_is_never_longer_than_one_turn_and_the_clock_resets_when_it_raises(monkeypatch):
    """Intention (BUILD_LOG 929): the gap since the last turn has no top (measured: one 3.2 h turn that trained
    nothing); a turn gets at most the untrained turn length, and a turn that raised does not hand the next one a
    longer gap."""
    import time
    from types import SimpleNamespace
    from warp2.work.side.eye import EyeStep
    from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
    step = object.__new__(EyeStep)
    step.shared = SimpleNamespace(state=None)
    step.share = 1.0
    step._since = time.monotonic() - 100000.0
    assert step._earned() == float(UNTRAINED_TURN_SECONDS)
    step._since = time.monotonic() - 10.0
    assert 0.0 < step._earned() <= 11.0
    step._since = time.monotonic() - 100000.0

    def boom():
        raise RuntimeError("the network this edit was for is gone")
    step._body = boom
    try:
        step.body()
    except RuntimeError:
        pass
    assert step._earned() < 5.0, "the clock was reset although the turn raised"


def test_the_eye_turn_clock_starts_once_the_eye_is_loaded(monkeypatch):
    """Intention (Andrew, 2026-11-01: "we need better training"): the side turns open no clock for the Eye step, and
    the step opens its own after the Eye is in memory — reading the Eye from disk is not taken from its training."""
    from contextlib import nullcontext
    from projects.behemoth_eye.eye import turn_clock
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    from warp2.work.side.turns import SideTurns
    step = _step(1.0)
    assert isinstance(SideTurns._turn_of(step, False), nullcontext)
    loaded_at, seen = [], {}

    class _Eye:
        def within(self, seconds):
            return nullcontext()

    def for_state(state):
        time.sleep(0.05)
        loaded_at.append(time.monotonic())
        return SimpleNamespace(eye=_Eye())
    monkeypatch.setattr(WarpEye, "for_state", staticmethod(for_state))
    step._since = time.monotonic() - 2.0
    step.share = 0.1

    def turn(warp, eye, said, earned, trained, started):
        clock = turn_clock.current()
        seen["started"], seen["deadline"] = clock.started, clock.deadline
        return {}
    monkeypatch.setattr(step, "_turn", turn)
    step._body()
    assert seen["started"] >= loaded_at[0]
    assert turn_clock.current() is None
