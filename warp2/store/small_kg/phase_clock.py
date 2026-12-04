# WARP3/warp2/store/small_kg/phase_clock.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/phase_clock.py
#  Used by   : warp2/store/small_kg/build.py (each phase of a small-KG build
#              timed and written into its layout.json beside built_in_seconds).
#  Uses      : time.
#  Description:
#    THE TIME EACH PART OF A BUILD TOOK. A build said only its whole time
#    (built_in_seconds), so ~1,677 s after indexing could not be named (Grok
#    721, Muse 2208). The clock is told when each phase ends; the seconds since
#    the last mark go to that phase. What it holds is written as "phases".
#  User intention (Andrew, 2026-10-16): measure first - step seconds and part
#    times - and fix by cost per return.
# ============================================================================
"""Time each phase of a small-KG build."""
from __future__ import annotations

import time


class PhaseClock:
    """Intention: seconds per named phase, each phase the time since the mark before it."""

    def __init__(self, now=time.time) -> None:
        """Intention: the clock to read, the first mark taken now, and no phase timed yet."""
        self.now = now
        self.last = now()
        self.phases: dict = {}

    def mark(self, phase: str) -> float:
        """Intention: the time since the last mark given to `phase` (added, if the phase comes again); that time."""
        at = self.now()
        took = at - self.last
        self.last = at
        self.phases[phase] = round(self.phases.get(phase, 0.0) + took, 1)
        return took
