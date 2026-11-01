# WARP2/warp2/record/quiet.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/quiet.py
#  Used by   : warp2/record/{children,processes,stamp,writes}.py,
#              warp2/work/web_lane.py, warp2/gate/slop_detector.py.
#  Uses      : stdlib os, subprocess.
#  Description:
#    The one place a background program is told not to open a window. On
#    Windows a console program (powershell, git, taskkill, python.exe) started
#    by a process with no console of its own — the window, or the runner the
#    watcher starts — gets a brand new console window that flashes up and
#    closes. CREATE_NO_WINDOW runs it with none. Elsewhere it is nothing.
#  User intention (Andrew, 2026-10-08): "a bunch of terminals were being
#    opened up and closing and ruining the user experience".
# ============================================================================
from __future__ import annotations

import os
import subprocess

# Intention: Windows' own flag; 0 everywhere else, so nothing changes there.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0


def flags(more: int = 0) -> int:
    """Intention: creationflags with no window, plus any the caller already needs."""
    return int(more) | NO_WINDOW


def quiet() -> dict:
    """Intention: keyword arguments for subprocess.run / Popen that open no window."""
    return {"creationflags": NO_WINDOW} if NO_WINDOW else {}
