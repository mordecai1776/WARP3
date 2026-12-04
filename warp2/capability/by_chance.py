# WARP3/warp2/capability/by_chance.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/by_chance.py
#  Used by   : warp2/capability/trial.py (every scored try),
#              warp2/capability/tests/test_a_try_says_how_often_a_guesser_does_as_well.py.
#  Uses      : (stdlib) math.
#  Description:
#    HOW OFTEN A GUESSER DOES AS WELL. A try scores the Eye on the examples it never saw - a fifth of one page,
#    so about twenty. On twenty examples one answer is five points, and "25% against 40% for guessing" or "50%
#    against 50%" (both read on 2026-12-03) cannot be told from luck by looking. This is the exact answer to the
#    one question that can be asked of a single try: if something always answered at the guessing rate, how often
#    would it get at least this many right out of this many. It is a count of chances, worked out exactly, with
#    no bar set anywhere: the try says the number and the reader, or a later rule, judges it.
#  User intention (Andrew, 2026-12-03 16:03): "anything we can do to make thing better" - (16:16) "keep going".
# ============================================================================
"""The exact chance that answering at the guessing rate gets at least this many right."""
from __future__ import annotations

from math import comb


def at_least_this_well(right: int, of: int, guessing: float) -> float:
    """Intention: the share of the time a guesser, right `guessing` of the time on each example, gets `right` or
    more of `of` examples right - the upper tail of the binomial, summed exactly."""
    if not 0 <= right <= of:
        raise ValueError(f"{right} right of {of} is not a count of answers")
    if not 0.0 <= guessing <= 1.0:
        raise ValueError(f"a guessing rate of {guessing} is not a share")
    return sum(comb(of, k) * guessing ** k * (1.0 - guessing) ** (of - k) for k in range(right, of + 1))


def said(right: int, of: int, guessing: float) -> str:
    """Intention: the same number in words for the note."""
    return f"a guesser gets {right} or more of {of} right {at_least_this_well(right, of, guessing):.0%} of the time"
