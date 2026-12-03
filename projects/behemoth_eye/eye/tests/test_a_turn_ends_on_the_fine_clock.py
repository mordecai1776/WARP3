# WARP3/projects/behemoth_eye/eye/tests/test_a_turn_ends_on_the_fine_clock.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_turn_ends_on_the_fine_clock.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : behemoth_eye.eye.turn_clock.
#  Description:
#    A turn that has ended says so even when the coarse clock has not ticked.
#    On Windows (Python 3.11) time.monotonic moves in ~15.6 ms ticks, so a
#    1e-9 s turn still said it had time left and the Eye book's upkeep began
#    an epoch after its turn was over (held_small
#    test_with_no_time_left_nothing_is_done failed 2 of 3 runs on the PC).
#    Here the coarse clock is held still to stand for one tick; the old code
#    says time is left, the new one does not.
#  User intention (Andrew, 2026-09-24): "if a limit really has to exist, make
#    it adaptive" - a turn's limit is only real if its end is read truly.
#    BUILD_LOG 2231.
# ============================================================================
"""A turn's end is read on the fine clock, not on the coarse tick."""
from __future__ import annotations

import time
from types import SimpleNamespace

from behemoth_eye.eye import turn_clock
from behemoth_eye.eye.turn_clock import TurnClock, turn


def _still_coarse_clock(monkeypatch):
    """Intention: time.monotonic held at one value, as Windows' 15.6 ms tick is between ticks."""
    monkeypatch.setattr(turn_clock, "time", SimpleNamespace(monotonic=lambda: 1000.0))


def test_a_turn_shorter_than_a_tick_has_nothing_left(monkeypatch):
    _still_coarse_clock(monkeypatch)
    clock = TurnClock(1e-9)
    time.sleep(0.001)
    assert clock.left() == 0.0 and clock.over()


def test_the_process_turn_is_over_inside_one_tick(monkeypatch):
    _still_coarse_clock(monkeypatch)
    with turn(1e-9):
        time.sleep(0.001)
        assert turn_clock.over(None) and turn_clock.current().left() == 0.0


def test_a_long_turn_still_has_its_time_and_its_deadline(monkeypatch):
    clock = TurnClock(60.0)
    assert 59.0 < clock.left() <= 60.0 and not clock.over()
    assert abs(clock.deadline - (clock.started + 60.0)) < 1e-9      # the deadline others read is unchanged
    assert TurnClock(None).left() is None and not TurnClock(0).over()


def test_a_deadline_moved_earlier_still_ends_the_turn():
    clock = TurnClock(60.0)
    clock.deadline = turn_clock.time.monotonic() - 1.0      # as the readers' and house tests end a turn early
    assert clock.over() and clock.left() == 0.0
