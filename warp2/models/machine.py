# WARP2/warp2/models/machine.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/machine.py
#  Used by   : warp2/models/leases.py (admission needs to know what there is),
#              warp2/run.py (`window` says what the machine has).
#  Uses      : stdlib os; warp2/settings.py. Checkpoint/CUDA sizing lives in
#              warp2/models/sizing.py and is invoked only when a person asks.
#  Description:
#    What this machine actually has, read honestly, with "unknown" as a real
#    answer rather than a guess dressed as a number.
#  User intention (Andrew):
#    "Never let a model quietly crawl on CPU while the record calls it a
#    generation attempt — a degraded run must name itself."
#    WARP's old device layer recorded ZERO decisions in 1,517,274 ledger
#    records. The ordinary endpoint/command path still needs no local probe;
#    `machine size|probe` now exposes it for direct checkpoints without making
#    torch a dependency of the rest of the tree.
# ============================================================================
from __future__ import annotations

import os

from warp2.settings import number

# What one lease may hold, in megabytes, when nothing says otherwise. A number
# a person can raise, not a fraction of a total this file may not be able to
# read — a share of an unknown is still unknown.
SHARE_MB = number("WARP2_MACHINE_SHARE_MB", 2_048, minimum=1)

# The answer when the machine will not say. A real answer, treated as a real
# answer everywhere: an unknown total does not become a total of zero, and it
# does not become a guess either.
UNKNOWN = -1


def memory_mb() -> int:
    """How much memory this machine has, or UNKNOWN.

    Intention: read from the operating system where the operating system will
    say, and refuse to invent it where it will not. WARP's device layer had
    fallbacks that produced a number under every condition, which meant nobody
    reading a number could tell a measurement from a default.
    """
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and size > 0:
            return int(pages * size // (1024 * 1024))
    except (ValueError, OSError, AttributeError):
        pass
    # Windows says so through the environment of a running process rather than
    # through sysconf; if nothing here answers, the honest answer is that
    # nothing here answers.
    return UNKNOWN


def workers() -> int:
    """How many things could reasonably run at once."""
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except AttributeError:
        return max(1, os.cpu_count() or 1)


def describe() -> dict:
    """What this machine has, said in words a person reads.

    Intention: one place the answer is formed, so a lease and a person are
    never told different things about the same machine.
    """
    total = memory_mb()
    return {
        "memory_mb": total,
        "workers": workers(),
        "share_mb": int(SHARE_MB),
        "knows_memory": total != UNKNOWN,
        "says": (f"{total} MB across {workers()} workers"
                 if total != UNKNOWN else
                 f"{workers()} workers; this machine does not say how much "
                 f"memory it has, so a lease is bounded by its own size only"),
    }
