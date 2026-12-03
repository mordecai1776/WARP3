# WARP3/warp2/record/swallowed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/swallowed.py
#  Used by   : the parts of warp2/, projects/behemoth_eye and
#              projects/centering_image that step past an error on purpose
#              (fix 7.6) — each says it here instead of dropping it.
#  Uses      : stdlib collections, logging, threading.
#  Description:
#    The one place an error a part chose to step past is said. Each is a
#    warning in the log (the runner's log, the window's console), named by
#    where it happened and what it was, and counted. A repeat of the same
#    error in the same place is written on its 1st, 2nd, 4th, 8th ... time,
#    so a failure in a paint timer cannot flood the log, and the count still
#    says how many there were.
#    2026-10-17: the counts also go into the RECORD, per step. The supervisor
#    takes `snapshot()` before a step's body and `since()` after it, and the
#    pathway writes what was stepped past, by place and error kind, on that
#    step's journal entry — so a repair that hides an error behind a
#    try/except still shows up in the record of the step it hid in.
#  User intention (Andrew, defect rule 7): no silent degradation. Fix plan 7.6:
#    "each either reports what failed or says why silence is right".
# ============================================================================
from __future__ import annotations

import logging
import threading
from collections import Counter

LOG = logging.getLogger("warp2.swallowed")

# Intention: how many times each (place, error kind) has been stepped past in
# this process, guarded so threads (the window's timers) count right.
_SEEN: Counter = Counter()
_LOCK = threading.Lock()


def _is_power_of_two(n: int) -> bool:
    """Intention: 1, 2, 4, 8 ... — the times a repeat is written, ever further apart."""
    return n > 0 and (n & (n - 1)) == 0


def noted(where: str, exc: BaseException) -> int:
    """Say an error that `where` steps past; how many times this one has been seen here.

    Intention: the caller keeps going, as it chose to; the error is not
    silent. Never raises — saying it must not become a new failure.
    """
    key = f"{where}: {type(exc).__name__}"
    with _LOCK:
        _SEEN[key] += 1
        seen = _SEEN[key]
    if _is_power_of_two(seen):
        try:
            LOG.warning("%s: %s: %s (seen %d time%s)", where, type(exc).__name__, str(exc)[:300],
                        seen, "" if seen == 1 else "s")
        except Exception:  # Intention: the log itself failing must not break the caller.
            pass
    return seen


def snapshot() -> dict:
    """Intention: the counts as they stand now, to compare a step's end against its start."""
    with _LOCK:
        return dict(_SEEN)


def since(before: dict) -> dict:
    """What was stepped past after `before` was taken: {"place: ErrorKind": times}.

    Intention: the part of the count that belongs to one step. Never raises —
    a broken tally must not fail the step it describes.
    """
    try:
        with _LOCK:
            now = dict(_SEEN)
        return {key: count - int(before.get(key, 0)) for key, count in sorted(now.items())
                if count - int(before.get(key, 0)) > 0}
    except Exception:
        return {}


def joined(*tallies: dict) -> dict:
    """Intention: add tallies from the parent and the child of one step into one."""
    out: dict = {}
    for tally in tallies:
        for key, count in (tally or {}).items():
            out[key] = out.get(key, 0) + int(count)
    return dict(sorted(out.items()))
