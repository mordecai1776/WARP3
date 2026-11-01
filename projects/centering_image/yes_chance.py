# WARP2/projects/centering_image/yes_chance.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/yes_chance.py
#  Used by   : projects/centering_image/readers.py (OllamaReader — the score
#              of every reader, and its comparison with a real picture).
#  Uses      : stdlib math, re.
#  Description:
#    The question every reader is asked about a picture — does it show the
#    subject, yes or no — and how its answer is read: the reader's own chance
#    of "yes" from the token chances the model service gives, and the word it
#    answered. A reader's chance of "yes" is its score (VQAScore).
#  User intention (Andrew, 2026-10-09): "ok lets get it done" — fix 3.2 of
#    claude/warp2_fix_plan_2026_10_09.md. The score was a number the model
#    wrote in free text, or for a caption model whether the subject's word
#    appeared ("Hard to tell if there is a cat" scored 1.0; check B3).
#    Method: Lin et al. 2024, arXiv 2404.01291 (VQAScore).
# ============================================================================
from __future__ import annotations

import math
import re

# Intention: the words that count as each answer, lower case and trimmed.
YES, NO = ('yes', 'y'), ('no', 'n')


def question(subject: str) -> str:
    """Intention: the one question, the same for every reader and every picture."""
    return (f'Does this picture show {subject}? Look only at what is visible. '
            'Answer with one word: yes or no.')


def same_question(subject: str) -> str:
    """Intention (fix 3.3): the comparison — a real picture first, the made one second."""
    return (f'The first picture is a real picture of {subject}. Does the second picture show '
            f'the same kind of thing, {subject}? Look only at what is visible. '
            'Answer with one word: yes or no.')


def answered(content: str) -> str:
    """The word the reader answered — "yes", "no", or "" when it said neither first.

    Intention: thinking a model wrote first is not its answer, so a <think>
    block is set aside before the first word is read.
    """
    text = re.sub(r'(?s)<think>.*?</think>', ' ', str(content or '')).strip().lower()
    first = re.findall(r'[a-z]+', text)[:1]
    word = first[0] if first else ''
    return 'yes' if word in YES else 'no' if word in NO else ''


def chance(logprobs: list) -> float | None:
    """The reader's chance of "yes" over "yes" and "no" at its first word, or None with no token chances.

    Intention: read where the answer is decided — the first token that is a
    word — from the alternatives the service gives there; with no
    alternatives, from the chosen token alone.
    """
    for entry in logprobs or []:
        token = _word(entry.get('token'))
        if not token:
            continue
        options = entry.get('top_logprobs') or []
        yes = sum(_p(o) for o in options if _word(o.get('token')) in YES)
        no = sum(_p(o) for o in options if _word(o.get('token')) in NO)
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


# Intention: a token's text as the word it is, so " Yes", "YES" and "yes" agree.
def _word(token) -> str:
    """Lower case, trimmed of spaces and marks."""
    return re.sub(r'[^a-z]', '', str(token or '').lower())


# Intention: a token chance from its log, never above one.
def _p(option: dict) -> float:
    """The probability of one alternative."""
    try:
        return min(1.0, math.exp(float(option.get('logprob'))))
    except (TypeError, ValueError, OverflowError):
        return 0.0
