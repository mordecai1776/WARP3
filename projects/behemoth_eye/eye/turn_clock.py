# WARP3/projects/behemoth_eye/eye/turn_clock.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/turn_clock.py
#  Used by   : eye/eye.py (Eye.within — the turn a look or a training runs
#              inside), eye/concept_cycle.py (the cascade stops at the turn's
#              end), projects/behemoth_eye/eye/warp_eye.py (train_pending),
#              warp2/work/side/eye.py, warp2/work/side/chat.py,
#              eye/tests/test_a_cascade_ends_at_its_turn.py.
#  Uses      : (stdlib) time (monotonic; perf_counter within one coarse
#              tick of a turn's end - BUILD_LOG 2231).
#  Description:
#    The clock a turn hands the Eye. A turn is given its seconds by the warp
#    (its measured share of the machine, warp2/work/side/eye.py `_earned`);
#    everything the Eye does inside that turn reads this one clock and stops
#    at its end — at the next place it can stop cleanly — keeping what it
#    did so far. No clock (None) is no limit, as a look outside a turn has
#    always been.
#  User intention (Andrew, 2026-10-30): "is there anything we can do to
#    improve training" / "go on and start making changes". Measured the same
#    day: train_eye ran 2:58 pm-10:00 pm (7 h) inside ONE look at a dense tag
#    side — the turn's seconds reached the training but the cascade inside a
#    look had no clock — and was abandoned at restart with nothing kept.
#    Andrew (2026-09-24): "if a limit really has to exist, make it adaptive";
#    (2026-10-02): "long waits for a possible failure are not acceptable —
#    split work into more small directed parts". BUILD_LOG 1001.
# ============================================================================
"""The turn's clock: the seconds a turn was given, read by everything the Eye does inside it."""
from __future__ import annotations

import time
from contextlib import contextmanager
from time import perf_counter as _fine_now

# Intention (BUILD_LOG 2231): the coarse clock's step. On Windows (Python 3.11) time.monotonic moves in ticks of about
# 15.6 ms, so a turn with less than one tick left still read as having time and work began after the turn had ended.
# Within one tick of the deadline the fine clock (perf_counter, monotonic too, read to the microsecond) also decides.
COARSE_TICK_S = 0.016

# Intention (BUILD_LOG 1008): the turn this whole process is inside, when a side step set one (`turn`) — read by every
# Eye in the process, so a look taken by any part of a step, or by a child process running a step, has the step's clock
# without the step having to find the Eye. The innermost turn is last.
_TURNS: list = []


class OutOfTurn(Exception):
    """Intention: raised where work cannot stop by itself (inside a paced read), caught where it can."""


class TurnClock:
    """Intention: when the turn ends, and whether it has."""

    def __init__(self, seconds: float | None) -> None:
        """Intention: `seconds` from now; None or nought is no limit."""
        self.started = time.monotonic()
        self.deadline = self.started + float(seconds) if seconds and float(seconds) > 0.0 else None
        # Intention (BUILD_LOG 2231): when the turn began and how long it was given, on the fine clock.
        self._fine_started = _fine_now()
        self._seconds = float(seconds) if self.deadline is not None else None

    def left(self) -> float | None:
        """Intention: seconds left (never below nought), or None when there is no limit."""
        if self.deadline is None:
            return None
        coarse = self.deadline - time.monotonic()
        if coarse > COARSE_TICK_S:
            return coarse
        # Intention (BUILD_LOG 2231): within one coarse tick of the end, the fine clock may already have passed it.
        return max(0.0, min(coarse, self._seconds - (_fine_now() - self._fine_started)))

    def over(self) -> bool:
        """Intention: whether the turn has ended."""
        return self.deadline is not None and self.left() <= 0.0

    def sooner(self, other: "TurnClock | None") -> "TurnClock":
        """Intention: of this clock and another, the one that ends first (a turn inside a turn keeps the shorter)."""
        if other is None or other.deadline is None:
            return self
        if self.deadline is None or other.deadline < self.deadline:
            return other
        return self


def over(clock) -> bool:
    """Intention: whether a clock that may be None has ended — this one, or the process's own turn."""
    for each in (clock, current()):
        if each is not None and each.over():
            return True
    return False


def current() -> "TurnClock | None":
    """Intention: the turn this process is inside now (the innermost), or None."""
    return _TURNS[-1] if _TURNS else None


@contextmanager
def inside(clock: "TurnClock"):
    """Intention (BUILD_LOG 2543): everything this process does inside the block is inside THIS clock - for a turn
    whose end is not known when it opens (warp2/room/store_step_jobs.py: a store step done outside the runner pays
    for its first write before it can do any work, so its turn is counted from when that write lands)."""
    _TURNS.append(clock)
    try:
        yield clock
    finally:
        _TURNS.pop()


@contextmanager
def turn(seconds: float | None):
    """Intention (BUILD_LOG 1008): everything this process does inside the block is inside a turn of `seconds` — the
    sooner of this and any turn already open. The side steps' door (warp2/work/side/turns.py) and the child bodies
    (blender_turn) open one, so no look anywhere runs past its step's time."""
    clock = TurnClock(seconds).sooner(current())
    _TURNS.append(clock)
    try:
        yield clock
    finally:
        _TURNS.pop()
