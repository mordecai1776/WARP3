# WARP3/warp2/research/reliability.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/reliability.py
#  Used by   : warp2/work/side/research_reliability.py (the turn that asks the models); tests.
#  Uses      : (stdlib) re.
#  Description:
#    HOW FAR A PIECE OF RESEARCH CAN BE RELIED ON WHEN THE WHOLE OF IT IS NOT
#    HELD. `asking` is what a model is shown: what the source is, how much of
#    it is held (its abstract or summary, not the paper), and what it is used
#    to support. `answer_of` reads the model's degree (nought to a thousand,
#    the KG's own scale for a score) and its reason out of what it said; a
#    reply with no degree that can be read gives none - never a guess.
#    `joined` is the degree all the models' answers come to (their mean) and
#    every model's reason beside it.
#  User intention (Andrew, 2026-11-19 17:43): "lets add a degree of reliability to research when it
#    is not the main source that we can get form all the models that touch it
#    with a reason on the tag." BUILD_LOG 1845r.
# ============================================================================
"""What a model is asked about a source held only in part, its answer read, and the models' answers joined."""
from __future__ import annotations

import re

MOST = 1000  # fault: ok the KG's own scale for a score (judgements are scored nought to a thousand)
_DEGREE = re.compile(r"(?:DEGREE|SCORE)\s*[:=]\s*(\d+)", re.I)
_REASON = re.compile(r"REASON\s*[:=]\s*(.+)", re.I | re.S)


def asking(source: dict) -> str:
    """Intention: the words a model is shown - the source, what part of it is held, what it is used for."""
    lines = ["A piece of research is used by this system, but the whole of it is not held - only the part below.",
             f"Title: {source.get('title', '')}", f"From: {source.get('provider', '')} ({source.get('source_type', '')})",
             f"Published: {source.get('published', '')}  Where: {source.get('venue', '')}",
             f"Why the whole is not held: {source.get('whole_state', '')}",
             f"The part that is held:\n{source.get('held', '')}",
             f"What it is used to support:\n{source.get('supports', '')}",
             f"How far can it be relied on for that, from 0 (not at all) to {MOST} (fully)? Answer in two lines:",
             "DEGREE: <a whole number>", "REASON: <one sentence saying why>"]
    return "\n".join(lines)


def answer_of(said: str) -> tuple:
    """Intention: (the degree, the reason) from a model's reply; (None, why not) when no degree can be read."""
    degree, reason = _DEGREE.search(said or ""), _REASON.search(said or "")
    if degree is None or int(degree.group(1)) > MOST:
        return None, "gave no degree that could be read"
    why = " ".join(reason.group(1).split()) if reason else ""
    return int(degree.group(1)), why or "gave no reason"


def joined(answers: list) -> tuple:
    """Intention: (the degree the models come to together - the mean of those that gave one; every model's reason
    with its degree) from [(model, degree or None, reason)]; (None, the reasons) when none gave a degree."""
    given = [degree for _model, degree, _why in answers if degree is not None]
    said = "; ".join(f"{model}: {why}" + (f" ({degree})" if degree is not None else "") for model, degree, why in answers)
    return (round(sum(given) / len(given)) if given else None), said
