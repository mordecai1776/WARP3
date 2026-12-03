# WARP3/warp2/record/detached.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/detached.py
#  Used by   : warp2/store/small_kg/fold.py (the small KG built again),
#              warp2/tags/dehydrated/kept_record.py (the record's files kept by
#              function).
#  Uses      : warp2/record/stop.py (runtime_dir), warp2/record/kept_file.py;
#              psutil when it is there; (stdlib) subprocess.
#  Description:
#    A LONG PIECE OF WORK STARTED OUTSIDE THE TURN, ONE AT A TIME. Some work
#    takes minutes and a turn takes seconds: it is started as a process of its
#    own (python -m <module> <args>), what it says written to a log under
#    state/diagnostics as it goes, and a record kept of it, so it is never
#    started twice at once - the record names its process, and a process that
#    has ended no longer counts as running.
#  User intention (Andrew, 2026-11-09): long-running work "need visuals as they
#    run" - the log says each step as it happens.
# ============================================================================
"""Start a module as a process of its own, once at a time, saying what it does in a log."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept


def _alive(pid: int) -> bool:
    """Intention: whether a process with this number is still running."""
    try:
        import psutil
        return psutil.pid_exists(int(pid))
    except ImportError:  # fault: ok without psutil a recorded run is taken as running
        return True


def running(name: str) -> dict:
    """Intention: the run of this name going now, as recorded ({} when none is)."""
    from warp2.record.stop import runtime_dir
    held = read_kept(runtime_dir() / "detached" / f"{name}.json", dict)
    return held if held and _alive(int(held.get("pid") or 0)) else {}


def start_once(name: str, module: str, args: list, root, state) -> dict:
    """Intention: `python -m module args` started from `root` unless a run of this name is going; what was done."""
    from warp2.record.stop import runtime_dir
    now = running(name)
    if now:
        return {"started": False, "why": f"already running since {now.get('at')}"}
    log = Path(state) / "diagnostics" / f"{name}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with open(log, "ab") as out:
        made = subprocess.Popen([sys.executable, "-u", "-m", module, *[str(a) for a in args]], cwd=str(root),
                                stdout=out, stderr=subprocess.STDOUT, creationflags=flags)
    write_kept(runtime_dir() / "detached" / f"{name}.json",
               {"pid": made.pid, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "module": module})
    return {"started": True, "pid": made.pid, "log": str(log)}
