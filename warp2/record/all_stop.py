# WARP3/warp2/record/all_stop.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/all_stop.py
#  Used by   : warp2/app/pages/home.py (the Stop button), warp2/ui/observer.py
#              (the cockpit's emergency stop), warp2/ask/window.py
#              (`halt_action`).
#  Uses      : warp2/record/stop.py (Halt — the flag, every mirror),
#              warp2/record/processes.py (Processes.stop_all — the kill);
#              stdlib threading.
#  Description:
#    A window's Stop does what ALL_STOP.bat does: the flag first, then every
#    process this system owns is ended. The flag is raised at once; the
#    ending can run beside the window so the window does not freeze while
#    each process is asked, then made, to end.
#  User intention (Andrew): "Stop is a kill switch, never a cooperative flag."
#    Found 2026-10-09 (check F3): the window buttons only raised the flag, so
#    the runner carried on until it reached its next step.
# ============================================================================
"""A person's stop from a window: the flag, then the kill."""
from __future__ import annotations

import threading
from pathlib import Path

from warp2.record.processes import Processes
from warp2.record.stop import Halt


def end_the_work() -> list:
    """Every process this system owns ended, and what happened to each.

    Intention: the same call ALL_STOP.bat makes (warp2/run.py `stop`), so the
    two can never disagree about what a stop ends. The calling process (the
    window) is kept.
    """
    return Processes().stop_all()


def halt(state: Path, reason: str, beside: bool = True) -> dict:
    """Raise the stop everywhere, then end the work; returns the stop's record.

    Intention: THE FLAG FIRST, THEN THE PROCESSES — a process that dies and
    restarts must come back to a raised stop. `beside` runs the ending on its
    own thread so a window's button returns at once; the flag is already up
    before it starts, so nothing new can begin while it works.
    """
    record = Halt(Path(state)).raise_stop(reason)
    if beside:
        threading.Thread(target=end_the_work, name="all-stop", daemon=True).start()
    else:
        record = {**record, "ended": end_the_work()}
    return record
