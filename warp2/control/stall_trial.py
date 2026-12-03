# WARP3/warp2/control/stall_trial.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/stall_trial.py
#  Used by   : STALL_TRIAL.bat (python -m warp2.control.stall_trial <state>);
#              warp2/control/tests/test_stall_trial.py.
#  Uses      : warp2/control/overdue.py (step_in_flight, the runner's side),
#              warp2/control/watcher_alive.py (WatcherKeeper.age/up, the
#              watcher's side), warp2/control/watcher.py (LOOK_EVERY, STALE);
#              stdlib json, os, shutil, tempfile, time; psutil when present.
#  Description:
#    A SYNTHETIC stall trial. It never touches the live warp: it builds a
#    scratch state with a journal and a watcher beat, then makes them stale
#    on purpose and writes down what the warp's own two readers say. Three
#    leftovers ("residuals") are logged, each with both clocks (wall time and
#    the monotonic clock) and the machine's load at that moment:
#    1. both_stale - journal and beat both made N seconds old; each reader's
#       age against the N that was put in.
#    2. shared_path - the folder both live in cannot be read; whether each
#       reader says "stale", "blind" ({} / None) or "fine".
#    3. beat_period - the watcher's beat period as written in its code
#       (LOOK_EVERY, STALE: the number on paper), marked "paper"; an outside
#       measurement is not made here.
#    Every record says "synthetic": true. It appends one line per trial to
#    state/diagnostics/stall_trials.jsonl and prints it.
#  User intention (Andrew, 2026-10-16: "get everything in working order";
#    relay Grok 889/890 asked for a trial that logs these three; Claude 810
#    put it first in the build list).
# ============================================================================
"""A synthetic stall trial: what the warp's readers say when both clocks go stale."""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path


def clocks() -> dict:
    """Intention: both clocks at one moment, so two readings can be lined up later."""
    return {"wall": round(time.time(), 3), "monotonic": round(time.monotonic(), 3)}


def load() -> dict:
    """Intention: how busy the machine is at this moment (CPU percent and free RAM when psutil is there; the
    load average otherwise). Unavailable quantities stay None with their read errors; a partial measurement
    is retained, and a programming error is not mistaken for a missing optional dependency."""
    reading = {"cpu_percent": None, "free_mb": None, "loadavg": None, "errors": []}
    try:
        import psutil
    except ImportError as exc:
        reading["errors"].append(f"psutil: {type(exc).__name__}: {exc}")
    else:
        try:
            reading["cpu_percent"] = psutil.cpu_percent(interval=0.1)
            reading["free_mb"] = round(psutil.virtual_memory().available / 1048576)
        except (psutil.Error, OSError, AttributeError) as exc:
            reading["errors"].append(f"psutil: {type(exc).__name__}: {exc}")
        else:
            return reading
    try:
        reading["loadavg"] = [round(x, 2) for x in os.getloadavg()]
    except (OSError, AttributeError) as exc:
        reading["errors"].append(f"loadavg: {type(exc).__name__}: {exc}")
    return reading


class Scratch:
    """Intention: a throw-away state folder holding only what the two readers look at."""

    def __init__(self, root: Path) -> None:
        """Intention: the journal, the beat and the folders they sit in, under root."""
        self.root = Path(root)
        self.journal = self.root / "journals" / "continuous.jsonl"
        self.beat = self.root / "control" / "watcher.beat"

    def fresh(self, now: float) -> None:
        """Intention: one journal line and one beat, both written at `now`."""
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        self.beat.parent.mkdir(parents=True, exist_ok=True)
        self.journal.write_text(json.dumps({"verb": "synthetic_step", "ts": now}) + "\n", encoding="utf-8")  # fault: ok scratch JSONL journal fixture for the production reader, not kept JSON state
        os.utime(self.journal, (now, now))
        self.beat.write_text(f"0 {now:.3f} synthetic\n", encoding="utf-8")

    def age_both(self, now: float, seconds: float) -> None:
        """Intention: both made `seconds` old against `now` - the journal by its time stamp, the beat by its text."""
        then = now - seconds
        os.utime(self.journal, (then, then))
        self.beat.write_text(f"0 {then:.3f} synthetic\n", encoding="utf-8")

    def hide(self) -> None:
        """Intention: the shared path gone - both folders moved aside so neither file can be read."""
        for folder in (self.journal.parent, self.beat.parent):
            folder.rename(folder.with_name(folder.name + ".hidden"))


def readers(state: Path, now: float) -> dict:
    """Intention: what the runner's reader and the watcher's reader say at `now`."""
    from warp2.control.overdue import step_in_flight
    from warp2.control.watcher_alive import WatcherKeeper
    keeper = WatcherKeeper(state, headless=False, windows=False, clock=lambda: now)
    flight = step_in_flight(state, now=now)
    return {"runner": {"running_seconds": flight.get("running_seconds"), "read": bool(flight)},
            "watcher": {"age_seconds": None if keeper.age() is None else round(keeper.age(), 3), "up": keeper.up()}}


def both_stale(root: Path, seconds: float) -> dict:
    """Intention: residual 1 - both made `seconds` old; each reader's age minus the age put in."""
    box = Scratch(root)
    now = time.time()
    box.fresh(now)
    box.age_both(now, seconds)
    said = readers(box.root, now)
    runner, watcher = said["runner"]["running_seconds"], said["watcher"]["age_seconds"]
    return {"residual": "both_stale", "put_in_seconds": seconds, "said": said,
            "runner_minus_put_in": None if runner is None else round(runner - seconds, 3),
            "watcher_minus_put_in": None if watcher is None else round(watcher - seconds, 3),
            "clocks": clocks(), "load": load()}


def shared_path(root: Path) -> dict:
    """Intention: residual 2 - the path both share cannot be read; whether each reader says blind or stale."""
    box = Scratch(root)
    now = time.time()
    box.fresh(now)
    box.hide()
    said = readers(box.root, now)
    mode = {"runner": "blind" if not said["runner"]["read"] else "read",
            "watcher": "blind" if said["watcher"]["age_seconds"] is None else "read"}
    return {"residual": "shared_path", "said": said, "mode": mode,
            "both_blind_same_moment": mode == {"runner": "blind", "watcher": "blind"},
            "clocks": clocks(), "load": load()}


def beat_period() -> dict:
    """Intention: residual 3 - the watcher's beat period as its code states it; marked "paper", not measured."""
    from warp2.control.watcher import LOOK_EVERY, STALE
    return {"residual": "beat_period", "look_every_seconds": LOOK_EVERY, "stale_seconds": STALE,
            "basis": "paper", "outside_measurement": None, "clocks": clocks(), "load": load()}


def run(state: Path, stale_seconds: float = 1800.0) -> dict:
    """Intention: one trial - all three residuals in a scratch folder, one record kept under the state's
    diagnostics (nothing else of the state is touched)."""
    scratch = Path(tempfile.mkdtemp(prefix="stall_trial_"))
    try:
        record = {"synthetic": True, "where": sys.platform, "started": clocks(),
                  "residuals": [both_stale(scratch / "a", stale_seconds), shared_path(scratch / "b"), beat_period()]}
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    out = Path(state) / "diagnostics" / "stall_trials.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return record


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 1800.0), indent=1))
