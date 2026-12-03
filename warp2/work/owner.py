# WARP3/warp2/work/owner.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/owner.py
#  Used by   : warp2/work/queue.py (whose turn it is),
#              warp2/work/tests/test_queue.py.
#  Uses      : nothing.
#  Description:
#    Whose work a unit is. A project, the WARP itself, or one of its other
#    duties — research, practice, describing, confirming. It is read from the
#    unit's target, because that is where the answer already is.
#      * owner_of(target, kind) — "projects/<name>", "warp2 (itself)", or
#        "duty: <kind>".
#    One name per owner, so "how long since this owner had a turn" is a
#    question the queue can ask.
#  User intention (Andrew, 2026-09-20): "make sure it works on all of the
#    projects each run", "and itself as well as the rest of its duitys" —
#    the machine must not spend a whole sitting on one project while the
#    others wait.
# ============================================================================
"""Whose work a unit is."""
from __future__ import annotations


def owner_of(target: str, kind: str = "") -> str:
    """The owner of a unit of work, from what it is about.

    Intention: a path says which project it belongs to; anything else is the
    machine's own duty of that kind. Nothing is invented — a target that says
    nothing gives "duty: work".
    """
    target = str(target or "").strip().replace("\\", "/")
    kind = str(kind or "").strip().lower() or "work"
    if target.startswith("projects/"):
        parts = target.split("/")
        return "projects/" + (parts[1] if len(parts) > 1 else "?")
    if target.startswith("warp2/") or target == "warp2" or target.startswith("warp2:"):
        return "warp2 (itself)"
    return f"duty: {kind}"
