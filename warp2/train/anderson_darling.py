# WARP3/warp2/train/anderson_darling.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/anderson_darling.py
#  Used by   : warp2/train/g_means.py (whether a group, seen along the line
#              its two halves lie on, is one normal-shaped group).
#  Uses      : torch (the GPU when the values are there); (stdlib) math.
#  Description:
#    The Anderson-Darling test for a normal shape, with the mean and the
#    spread taken from the values themselves (Stephens 1974, the form G-means
#    uses). statistic() is A*2: how far the values' sorted spread is from a
#    normal one, weighted toward the tails, with the small-sample correction
#    A2 * (1 + 4/n - 25/n^2). looks_normal() says whether that is within the
#    critical value at the significance G-means uses.
#  User intention (Andrew, 2026-11-14): "I saw an advancement in something it
#    was for k search or k means and the advancenced one had a g instead of a
#    k see if you can find it and add that to where we can use it" - then
#    "yep g means can we use that". This test is the part of G-means that
#    decides, from the data alone, whether a group is one group or more.
# ============================================================================
"""The Anderson-Darling normal-shape test, as G-means uses it."""
from __future__ import annotations

import math

import torch

# Intention: the critical value for A*2 at the significance G-means is run
# at (alpha = 0.0001), from Hamerly & Elkan 2003 ("Learning the k in
# k-means", NIPS 16). A small alpha means a group is split only on strong
# evidence that it is more than one group.
CRITICAL = 1.8692

# Intention: the fewest values the test can speak about. The small-sample
# correction 1 + 4/n - 25/n^2 is above nought only when n^2 + 4n - 25 > 0,
# that is n > (-4 + sqrt(16 + 100)) / 2 = 3.39 - so 4 values. Below that the
# formula itself has no meaning; the limit comes from the formula, not from a
# chosen number.
SMALLEST_TESTED = math.floor((-4 + math.sqrt(4 * 4 + 4 * 25)) / 2) + 1


def statistic(values: torch.Tensor) -> float:
    """A*2 for the values: their distance from a normal shape, corrected for few values.

    Intention: the values are put in order and standardised by their own mean
    and spread (sample spread, n - 1), then A2 = -n - (1/n) * sum over i of
    (2i - 1) * [log F(z_i) + log(1 - F(z_(n+1-i)))], with F the normal curve's
    running share. log(1 - F(z)) is worked out as log F(-z) (log_ndtr), so a
    value far out in a tail gives a large, exact answer and never log(0).
    """
    x = values.to(torch.float64).flatten().sort().values
    n = x.numel()
    z = (x - x.mean()) / x.std()
    i = torch.arange(1, n + 1, dtype=torch.float64, device=x.device)
    tails = torch.special.log_ndtr(z) + torch.special.log_ndtr(-z.flip(0))
    a2 = -n - float(((2 * i - 1) * tails).sum()) / n
    return a2 * (1 + 4 / n - 25 / n ** 2)


def looks_normal(values: torch.Tensor) -> bool:
    """Whether the values could be one normal-shaped group, at G-means' significance.

    Intention: too few values to test, or values that do not spread at all,
    give no evidence of more than one group, so the group stays whole.
    """
    if values.numel() < SMALLEST_TESTED:
        return True
    if float(values.to(torch.float64).std()) == 0.0:
        return True
    return statistic(values) <= CRITICAL
