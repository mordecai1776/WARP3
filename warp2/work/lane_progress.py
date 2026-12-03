# WARP3/warp2/work/lane_progress.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/lane_progress.py
#  Used by   : warp2/work/card_lane.py, observer, etc.
#  Uses      : json, os, time, pathlib.
#  Description:
#    Small live progress snapshots, separate from completed-work journals.
#  User intention (Andrew, 2026-10-04):
#    "visible and bounded picture-recognition checks" - report live liveness
#    and progress without masquerading or relying on stale journals.
# ============================================================================
"""Small live progress snapshots, separate from completed-work journals."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from warp2.util import atomic_write_bytes


# Intention: Record small live progress snapshots for a lane without waiting
# for long-running journal steps.
class Progress:
    def __init__(self, state, verb, target, lane="card"):
        """Intention: set the lane's progress file path, what is being done to what, and when it started."""
        self.path = Path(state) / "lanes" / f"{lane}.progress.json"
        self.verb, self.target = verb, target
        self.started = time.time()
        self.written = 0.0

    def write(self, done, total, checks=0, total_checks=0, status="running", error=""):
        """Intention: write the lane's current progress to its file, at most every 2 seconds while running."""
        now = time.time()
        if status == "running" and done != 0 and now - self.written < 2:
            return
        row = {"pid": os.getpid(), "at": now, "started": self.started,
               "verb": self.verb, "target": self.target, "status": status,
               "done": done, "total": total, "checks": checks, "total_checks": total_checks,
               "error": error}
        atomic_write_bytes(self.path, json.dumps(row).encode("utf-8"))
        self.written = now


# Intention: Read liveness separately from progress, verifying the progress
# belongs to the live heartbeat PID.
def read(state, lane):
    """Return liveness separately from progress; never reuse another process's work."""
    folder = Path(state) / "lanes"
    now = time.time()
    try:
        pid, beat = (folder / f"{lane}.beat").read_text().split()[:2]
        result = {"heartbeat_age": max(0., now - float(beat)), "pid": int(pid)}
    except (OSError, ValueError):
        return {}
    try:
        row = json.loads((folder / f"{lane}.progress.json").read_text())
        if row.get("pid") == int(pid) and row.get("status") == "running":
            result["progress"] = row
            result["progress_age"] = max(0., now - float(row["at"]))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return result
