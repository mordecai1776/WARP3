# WARP3/projects/behemoth_eye/eye/phase_clock.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/phase_clock.py
#  Used by   : eye/eye.py (Eye.train_set - marks its phases; Eye.last_set_phases), eye/warp_eye.py
#              (WarpEye.train_pending - puts each class's phases on the train_eye receipt),
#              eye/tests/test_a_class_says_where_its_seconds_went.py.
#  Uses      : time (monotonic clock only), functools.wraps (the train_set exit wrapper).
#  Description:
#    WHERE A CLASS'S SECONDS WENT. A train_eye turn of 634 s (2026-12-04 11:41 UTC, journal 23729) taught eight of
#    nine classes as "a weighted block (out of time)", and its receipt could not say why: preparing the rows,
#    reading the held-back pieces, or fitting. Codex 778 asked for the three apart on the same receipt. A
#    PhaseClock is opened at the start of a training and told each time the work moves to another phase; said()
#    gives the seconds of each phase, the seconds given, and the phase it was in when it was read - so a training
#    whose time ran out says in which phase it ran out.
#    BUILD_LOG 2628: phases_at_exit snapshots the running phase at train_set exit, including exception exits,
#    before a caller can run fallback block work. Later reads return copies of those measurements.
#  User intention (Andrew, 2026-10-02): "long waits for a possible failure are not acceptable" - the wait has to
#    be seen to be cut.
# ============================================================================
from __future__ import annotations

import time
from functools import wraps


def phases_at_exit(train):
    """Intention: snapshot this call's phase clock on every exit, before the caller can do fallback work."""
    @wraps(train)
    def measured(self, *args, **kwargs):
        """Intention: preserve the training's result or exception and snapshot only the clock it created."""
        previous = getattr(self, "last_set_phases", None)
        try:
            return train(self, *args, **kwargs)
        finally:
            clock = getattr(self, "last_set_phases", None)
            if clock is not None and clock is not previous:
                clock.snapshot()
    return measured


class PhaseClock:
    """Intention: the seconds of one training split by phase, and the phase it is in now."""

    def __init__(self, given: float = 0.0, first: str = "preparing") -> None:
        """Intention: the clock starts in `first`; `given` is the seconds the training was given (0: no limit)."""
        self.given = float(given or 0.0)
        self.began = time.monotonic()
        self.seconds: dict[str, float] = {}
        self.now = first
        self._since = self.began
        self._snapshot = None

    def into(self, phase: str) -> None:
        """Intention: the time since the last change goes to the phase that was running; `phase` runs from now."""
        moment = time.monotonic()
        self.seconds[self.now] = self.seconds.get(self.now, 0.0) + (moment - self._since)
        self.now, self._since = phase, moment

    def said(self) -> dict:
        """Intention: running measurements before exit, or independent copies of the exit snapshot afterwards."""
        reading = self._snapshot if self._snapshot is not None else self._reading()
        return {**reading, "phases": dict(reading["phases"])}

    def snapshot(self) -> None:
        """Intention: close the running interval once, at train_set exit; fallback belongs to no training phase."""
        if self._snapshot is None:
            self._snapshot = self._reading()
            self._snapshot["interval"] = "train_set until exit; fallback block separate"

    def _reading(self) -> dict:
        """Intention: each phase's seconds (the running one counted up to now), the seconds given, the total and
        the phase it was in when read - a training cut by its time says here where it was cut."""
        moment = time.monotonic()
        phases = dict(self.seconds)
        phases[self.now] = phases.get(self.now, 0.0) + (moment - self._since)
        return {"phases": {k: round(v, 3) for k, v in phases.items()},
                "given": round(self.given, 3) if self.given else None,
                "total": round(moment - self.began, 3), "ended_in": self.now}
