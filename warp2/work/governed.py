# WARP3/warp2/work/governed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/governed.py
#  Used by   : warp2/work/sources.py (derive: governed targets are not offered),
#              warp2/work/loop.py (cannot_succeed: an open governed unit is set
#              down without a model call), warp2/work/side/self_repair.py.
#  Uses      : warp2/record/guards.py (GOVERNED_PATHS — read, never changed),
#              warp2/improve/home.py (the self project is not governed).
#  Description:
#    One question: is this target a part of the system that governs change?
#    The write guard refuses any change to those parts from inside a run, so
#    work aimed at them can never close. Asking before the work is made keeps
#    the loop from spending passes on it.
#  User intention (Andrew, 2026-09-23):
#    "watch for errors and look for places that can be improved." Measured
#    that morning: 44 refusals in the record for work on warp2/record/ and
#    warp2/gate/ files — a test unit for each file of the record in turn, each
#    derived, given a context, then refused by the guard.
# ============================================================================
from __future__ import annotations

from warp2.record.guards import GOVERNED_PATHS


def governed(target) -> str:
    """The governed mark this target matches, or "" when the run may change it.

    Intention: the SAME test the guard uses (`mark in path`, lower case, with
    forward slashes), so the two can never disagree. A `connect` target such
    as `warp2/record/chain.py::verify` matches by its file part, like the guard.
    """
    low = str(target or "").replace("\\", "/").lower()
    # Intention: the guard lets the self project through (warp2/improve/), so
    # this answer does too — the two must never disagree.
    from warp2.improve.home import in_self_project
    if in_self_project(low):
        return ""
    return next((mark for mark in GOVERNED_PATHS if mark in low), "")
