# WARP3/warp2/train/teach_order.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/teach_order.py
#  Used by   : warp2/train/finetune.py (LoRATrainer.train_epoch — the order
#              each epoch visits every example in).
#  Uses      : stdlib math, random.
#  Description:
#    Every example, every epoch, in an order drawn by weight: heavier examples
#    tend to come earlier, every example comes once, and the same seed gives
#    the same order. (Weighted random order: each example's key is u^(1/w),
#    largest first — Efraimidis and Spirakis' weighted sampling without
#    replacement.)
#  User intention (Andrew): "the training should be everything that is known
#    with the added mistake but each thing should have its own weighting."
#    Found 2026-10-09 (check A2): the trainer only ever took the first 50
#    rows of a 2,594-row dataset, in file order; weights chose none of them.
# ============================================================================
"""The order an epoch teaches every example in, drawn by weight."""
from __future__ import annotations

import math
import random


def teach_order(weights: list, seed) -> list:
    """Every index once, heavier ones tending earlier, the same for the same seed.

    Intention: weight already scales each example's loss; the order adds that
    what matters most is met while the round is freshest. A weight of 0 or
    less, or one that is not a number, is taken as the lightest there is
    rather than dropped — nothing known is left out of the epoch.
    """
    draw = random.Random(str(seed))
    keyed = []
    for index, weight in enumerate(weights):
        try:
            w = float(weight)
        except (TypeError, ValueError):
            w = 0.0
        w = w if w == w and w > 0.0 else 1e-6
        u = draw.random() or 1e-12
        keyed.append((math.log(u) / w, index))
    keyed.sort(reverse=True)
    return [index for _, index in keyed]
