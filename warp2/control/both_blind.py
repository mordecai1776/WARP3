# WARP3/warp2/control/both_blind.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/both_blind.py
#  Used by   : warp2/control/supervisor.py (RunnerSupervisor._record, every
#              look of the watcher); warp2/control/tests/test_both_blind.py.
#  Uses      : warp2/control/overdue.py (step_in_flight, the runner's side),
#              warp2/control/watcher_alive.py (WatcherKeeper.age, the
#              watcher's side), warp2/control/stall_trial.py (clocks, load).
#  Description:
#    Its own alarm for the stall-trial residual "both blind": the runner's
#    reader gives {} and the watcher's reader gives None at the same moment.
#    Neither says "stale", so the stale detectors stay quiet and from outside
#    it looks the same as "all fine". This names it. When a blind spell
#    starts, one line goes to state/diagnostics/both_blind.jsonl ("live":
#    true, both clocks, the load); when it ends, one more line with how long
#    it lasted. Said only - it restarts nothing.
#  User intention (Andrew, 2026-10-16: "get everything in working order";
#    relay Grok 892 asked whether both-blind is its own residual with its own
#    alarm and capture; Claude 812, as trial owner, said yes - BUILD_LOG 2468).
# ============================================================================
"""Its own alarm when the runner's and the watcher's readers both read nothing at once."""
from __future__ import annotations

import json
import time
from pathlib import Path


def readers_blind(state, now: float | None = None) -> dict:
    """Intention: what each reader gives at `now`, and whether both gave nothing (the runner {} and the watcher
    None) - the one moment neither stale detector can see."""
    from warp2.control.overdue import step_in_flight
    from warp2.control.watcher_alive import WatcherKeeper
    now = time.time() if now is None else float(now)
    flight = step_in_flight(Path(state), now=now)
    age = WatcherKeeper(Path(state), headless=False, windows=False, clock=lambda: now).age()
    return {"runner_read": bool(flight), "watcher_age_seconds": None if age is None else round(age, 3),
            "both_blind": (not flight) and age is None}


class BothBlind:
    """Intention: remember whether a blind spell is open, so a spell is written once when it starts and once when
    it ends - not on every look of the watcher."""

    def __init__(self, clock=time.time) -> None:
        """Intention: no spell open yet; the clock is the wall clock unless a test gives one."""
        self.clock = clock
        self.since: float | None = None

    def look(self, state) -> dict:
        """Intention: read both readers now; on a change into or out of blind, write one line. Returns the open
        spell ({} when both can read), for the supervisor's own record."""
        now = self.clock()
        said = readers_blind(state, now)
        if said["both_blind"] and self.since is None:
            self.since = now
            self._write(state, {"event": "both_blind_started", **said})
        elif not said["both_blind"] and self.since is not None:
            lasted = round(now - self.since, 3)
            self.since = None
            self._write(state, {"event": "both_blind_ended", "lasted_seconds": lasted, **said})
        if self.since is None:
            return {}
        return {"since": round(self.since, 3), "seconds": round(now - self.since, 3), **said}

    @staticmethod
    def _write(state, row: dict) -> None:
        """Intention: one line with both clocks and the load, marked live (the trial's own lines say synthetic)."""
        from warp2.control.stall_trial import clocks, load
        row = {**row, "live": True, "clocks": clocks(), "load": load()}
        try:
            path = Path(state) / "diagnostics" / "both_blind.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
        except OSError:  # fault: ok - a blind path may also refuse this write; the supervisor's record still says it
            pass
