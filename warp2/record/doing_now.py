# WARP3/warp2/record/doing_now.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/doing_now.py
#  Used by   : warp2/record/pathway.py (Pathway.act - every step, as it starts and as it ends);
#              warp2/control/status.py (status.json's workload - read_now, each lane's step);
#              warp2/record/tests/test_a_lane_says_what_it_is_doing.py.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept); (stdlib) os, time, pathlib.
#  Description:
#    WHAT A LANE IS DOING NOW, SAID BY THE LANE ITSELF. One small file a run (state/lanes/<run>.now.json),
#    written over as each step starts and as it ends: while a step runs - its verb, its target, when it started
#    and which process; after it - the step that just ended, how it ended, how long it took, and since when the
#    lane has been between steps. Anyone can read it without the watcher, the window or a model: a lane that has
#    been inside one step for an hour says which step. Nothing piles up: one file a run, written over.
#  User intention (Andrew, 2026-11-21 18:24): "do it all" - of Claude's list, first: "Each lane says what step it's
#    in" (the research lane had been silent for an hour and nothing could say why). Project principle Clean:
#    nothing left behind (one file, written over).
# ============================================================================
"""What a lane is doing now - the step and since when - written by the lane itself."""
from __future__ import annotations

import os
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept


class DoingNow:
    """Intention: one run's 'now' file - the step it is in, or the one it last ended."""

    def __init__(self, state, run_id: str) -> None:
        """Intention: where this run's file lives (state/lanes/<run>.now.json)."""
        self.path = Path(state) / "lanes" / f"{run_id}.now.json"

    def _write(self, said: dict) -> None:
        """Intention: the file written over whole, so a reader never sees half of it."""
        try:
            write_kept(self.path, said)
        except OSError:  # fault: ok saying what a lane does never stops the step (a synced folder can hold the file a moment)
            return

    def began(self, verb: str, target: str) -> None:
        """Intention: a step has started - what it is, on what, since when, in which process."""
        self._write({"doing": verb, "target": str(target), "since": time.time(),
                     "since_text": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": os.getpid()})

    def ended(self, verb: str, outcome: str, seconds: float) -> None:
        """Intention: the step has ended - which, how and how long; the lane is between steps since now."""
        self._write({"doing": None, "last": verb, "outcome": str(outcome), "seconds": round(float(seconds), 1),
                     "since": time.time(), "since_text": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": os.getpid()})


def read_now(state, run_id: str) -> dict | None:
    """Intention: what a run's file says, with how long ago it was written; None when it has none yet."""
    said = read_kept(Path(state) / "lanes" / f"{run_id}.now.json", None)
    if said is None:
        return None
    said["for_seconds"] = round(time.time() - float(said["since"]), 1)
    return said
