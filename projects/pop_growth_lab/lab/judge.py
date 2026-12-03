# WARP3/projects/pop_growth_lab/lab/judge.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/judge.py
#  Used by   : lab/merge.py, lab/divide_run.py, lab/forms_run.py, lab/eye_census.py; tests.
#  Uses      : behemoth_eye/eye/keep_if_better.py (share_noise).
#  Description:
#    THE FAIR MEASURE FOR CHANGES OF STRUCTURE: AS RIGHT, FOR FEWER WEIGHTS. A change of structure (two concepts
#    merged into one pair; a part divided out and plugged back; subgroups plugged in) is kept when
#      1. on pieces never shown it is AS RIGHT as what it replaces - not lower by more than that reading's own
#         noise, sqrt(p(1-p)/n) (the Eye's keep-if-better rule); and
#      2. it uses FEWER WEIGHTS in all, a shared part counted once.
#    WHY NOT BITS (seen 2026-11-28 in the census, the divide run and the merge run): description length charged
#    half the bits it takes to count the pieces for every weight - 5 bits at 1,024 pieces - while a pair has
#    thousands of weights (its input is 512 wide) and all its answers cost about a thousand bits at most. So fewer
#    weights won whatever the answers said: two different concepts were merged, and nearly every pair of the live
#    Eye "should" have been. Here the answers are judged on rows never shown, by their own noise, and weights only
#    decide between things that are as right. Bits are still written beside each result, never used to decide.
#  User intention (Andrew, 2026-11-27 17:31): "a continuing better and more accurate score with less resources";
#    2026-11-28 11:35: nothing is to wait on him - the measure is the builder's to set right.
# ============================================================================
"""As right on rows never shown, for fewer weights: the rule that decides changes of structure."""
from __future__ import annotations


def as_right(right: float, was: float, rows: int) -> bool:
    """Intention: whether a share right is as good as the one it is set against - not below it by more than
    that reading's own noise on this many rows never shown."""
    from behemoth_eye.eye.keep_if_better import share_noise, worse
    return not worse(float(was), float(right), share_noise(was, rows))


def pays(right: float, was: float, rows: int, weights: float, weights_was: float) -> bool:
    """Intention: a change of structure is kept - as right, and fewer weights in all."""
    return as_right(right, was, rows) and float(weights) < float(weights_was)
