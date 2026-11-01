# WARP2/warp2/models/yes_no.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/yes_no.py
#  Used by   : warp2/models/inference.py (--chance: a yes/no question read
#              from the token chances), warp2/make/judges.py through the
#              fleet's `chance`.
#  Uses      : (stdlib) math, re.
#  Description:
#    The chance a model gives "yes" over "yes" and "no" at the first word of
#    its answer, read from the token chances the local service returns. A
#    verdict read this way cannot be unreadable: there is no text to parse,
#    only how likely the model finds each fixed option. None when the service
#    gave no token chances, so the caller can fall back to the text path and
#    say it did.
#  User intention (Andrew, 2026-10-16, item f): "JUDGES BY FIXED-OPTION
#    SCORING" — score the fixed options directly so an unreadable verdict
#    cannot happen; keep the text path only where logprobs are not
#    available, and record which path each verdict used.
#    Method: Lin et al. 2024, arXiv 2404.01291 (VQAScore) — the same reading
#    projects/centering_image/yes_chance.py already uses for the picture
#    readers.
# ============================================================================
"""A yes/no answer read as a chance from the token chances."""
from __future__ import annotations

import math
import re

# Intention: the words that count as each fixed option, lower case and trimmed.
YES, NO = ("yes", "y"), ("no", "n")


def chance(logprobs) -> float | None:
    """The chance of "yes" over "yes" and "no" at the first word token, or None with no token chances.

    Intention: read where the answer is decided — the first token that is a
    word — from the alternatives the service gives there; with no
    alternatives, from the chosen token alone.
    """
    for entry in logprobs or []:
        if not isinstance(entry, dict):
            continue
        token = _word(entry.get("token"))
        if not token:
            continue
        options = entry.get("top_logprobs") or []
        yes = sum(_p(o) for o in options if isinstance(o, dict) and _word(o.get("token")) in YES)
        no = sum(_p(o) for o in options if isinstance(o, dict) and _word(o.get("token")) in NO)
        if yes + no > 0:
            return round(yes / (yes + no), 6)
        # Intention: no alternatives given — the chosen word's own chance, the
        # rest counted as the other answer.
        if token in YES:
            return round(_p(entry), 6)
        if token in NO:
            return round(1.0 - _p(entry), 6)
        return None
    return None


def _word(token) -> str:
    """Intention: a token's text as the word it is, so " Yes", "YES" and "yes" agree."""
    return re.sub(r"[^a-z]", "", str(token or "").lower())


def _p(option: dict) -> float:
    """Intention: one alternative's probability from its log, never above one."""
    try:
        return min(1.0, math.exp(float(option.get("logprob"))))
    except (TypeError, ValueError, OverflowError):
        return 0.0
