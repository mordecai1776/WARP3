# WARP3/warp2/record/intent_now.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/intent_now.py
#  Used by   : warp2/record/resume.py (Resume.step: the intent key of the
#              step whose body is running), warp2/given/settle_bracket.py
#              (each Giver bracket line names the step it ran inside).
#  Uses      : stdlib contextvars, contextlib.
#  Description:
#    THE INTENT KEY OF THE STEP NOW RUNNING. Every altering step writes its
#    intent (a key, receipts.key_for) BEFORE its body runs, and its journal
#    line carries the same key as "receipt" after. While the body runs, this
#    file holds that key and verb, so work done deep inside the step (a Giver
#    settlement inside do_work) can name the exact step it belongs to - no
#    guessing from pid and time, and it still holds when the step never
#    writes its journal line (a cut-off do_work keeps its intent line).
#    A context variable, not a global: two steps in two threads or tasks each
#    see their own key; code outside any step sees none.
#  User intention (Andrew, 2026-10-16 standing grant; defect rule 7: no
#    silent degradation). Asked on the relay by Codex 869 (via Muse 3557,
#    2026-12-11): join Giver brackets to their do_work by an existing
#    pre-execution intent key, mapped to the terminal journal seq after;
#    pid+time only as an inferred fallback. BUILD_LOG 2878.
# ============================================================================
"""The intent key and verb of the step whose body is running now, or nothing."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

_CURRENT: ContextVar = ContextVar("warp_step_intent", default=None)


@contextmanager
def within(key: str, verb: str):
    """Intention: for the length of a step's body, its intent key and verb are the current ones; put back after."""
    token = _CURRENT.set({"intent": str(key or ""), "verb": str(verb or "")})
    try:
        yield
    finally:
        _CURRENT.reset(token)


def current() -> dict:
    """Intention: {"intent", "verb"} of the step running now, or {} outside any step."""
    found = _CURRENT.get()
    return dict(found) if found else {}
