# WARP3/warp2/room/machine.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/machine.py
#  Used by   : warp2/record/supervisor.py (each child is told how many
#              processor threads it may use).
#  Uses      : psutil.
#  Description:
#    THE PROCESSOR, AS IT IS NOW. How many logical cores this machine has and
#    how many stood idle since it was last asked; a step's child is told to
#    use that many threads (OMP_NUM_THREADS, MKL_NUM_THREADS, WARP3_THREADS),
#    so the same step uses a whole big machine and leaves a busy small one
#    (or one running a game) room to breathe. At least one; never more than
#    the machine has. A thread count a person set by hand is left alone.
#  User intention (Andrew, 2026-11-09 18:37): "It also needs to be adapted
#    towards what computer it's on. It needs to be adaptive all the way down
#    to the hardware." (BUILD_LOG 1482.)
# ============================================================================
"""How many processor threads a step may use now, from the cores standing idle."""
from __future__ import annotations

import os

# Intention: the settings the common number libraries (and the WARP) read for how many threads to use.
THREAD_ENVS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "WARP3_THREADS")


def idle_threads(cores=None, busy=None) -> int:
    """Intention: the cores that stood idle since last asked - at least one, at most all of them."""
    import psutil
    cores = int(cores if cores is not None else (psutil.cpu_count(logical=True) or 1))
    busy = float(busy if busy is not None else psutil.cpu_percent(interval=None))
    return max(1, min(cores, int(round(cores * (100.0 - busy) / 100.0))))


def thread_env(threads: int, environ=None) -> dict:
    """Intention: {setting: value} to hand a child - only the settings a person has not set by hand."""
    environ = os.environ if environ is None else environ
    return {name: str(int(threads)) for name in THREAD_ENVS if name not in environ}
