# WARP2/projects/behemoth_eye/eye/concept_scale.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/concept_scale.py
#  Used by   : eye/concepts.py (ConceptPair reads and learns through its
#              Scale and Balance when it has them), eye/keeping.py (saved
#              and given back with the pair), eye/warp_pictures.py (gives
#              every picture concept its own).
#  Uses      : torch.
#  Description:
#    Two small things a concept pair can carry:
#      * Scale — what the pair reads, measured against everything it has
#        been taught so far: each number less its running mean, over its
#        running spread (Welford's running mean and variance). The Eye's
#        first look at two different photos differs by only about 8% of
#        its size; the pair learned the shared 92% and answered every
#        picture the same. Measured against what it has seen, the
#        difference is what is left.
#      * Balance — how many "is" and "is not" lessons the pair has had;
#        each lesson counts so that the two sides weigh the same in all,
#        however many more of one there are. A concept shown three cats
#        and twenty-one other pictures learned to say "not" to everything.
#  User intention (Andrew, 2026-10-03): "It should use everything for
#    training"; "We should add randomly generated images to the training as
#    well"; "we need to weight the negative and random in the training block
#    as well". Measured 2026-10-03 (build log 243): held-out cat-vs-rest
#    rank score 0.46-0.50 for every combination without these, 0.57-0.75
#    with them.
# ============================================================================
"""A concept pair's running scale and its is / is-not balance."""
from __future__ import annotations

import torch


class Scale:
    """Running mean and spread of every number a pair reads (Welford)."""

    def __init__(self) -> None:
        """Intention: nothing seen yet; until two rows are seen, inputs pass as they are."""
        self.count = 0
        self.mean = None
        self.m2 = None

    def learn(self, inputs: torch.Tensor) -> None:
        """Intention: every row taught moves the running mean and spread (batched Welford update, exact)."""
        x = inputs.detach().float().cpu().reshape(-1, inputs.shape[-1])
        if x.shape[0] == 0:
            return
        n_b, mean_b = x.shape[0], x.mean(dim=0)
        m2_b = ((x - mean_b) ** 2).sum(dim=0)
        if self.mean is None:
            self.count, self.mean, self.m2 = n_b, mean_b, m2_b
            return
        total = self.count + n_b
        delta = mean_b - self.mean
        self.mean = self.mean + delta * (n_b / total)
        self.m2 = self.m2 + m2_b + delta ** 2 * (self.count * n_b / total)
        self.count = total

    def __call__(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: inputs measured against what was seen: (x - mean) / spread; a number that never varied is only centred."""
        if self.mean is None or self.count < 2:
            return inputs
        spread = (self.m2 / (self.count - 1)).sqrt()
        spread = torch.where(spread > 0, spread, torch.ones_like(spread))
        return (inputs.float() - self.mean.to(inputs.device)) / spread.to(inputs.device)

    def kept(self) -> dict:
        """Intention: the scale as plain data, to be saved with its pair."""
        return {"count": self.count, "mean": self.mean, "m2": self.m2}

    @classmethod
    def restore(cls, kept) -> "Scale | None":
        """Intention: a saved scale back; nothing saved gives no scale."""
        if not kept:
            return None
        scale = cls()
        scale.count, scale.mean, scale.m2 = int(kept["count"]), kept["mean"], kept["m2"]
        return scale


class Balance:
    """How many lessons each side has had, so the two sides weigh the same."""

    def __init__(self, is_it: float = 0.0, is_not: float = 0.0) -> None:
        """Intention: how many lessons each side has had."""
        self.is_it, self.is_not = float(is_it), float(is_not)

    def rate(self, is_it: bool, rate: float) -> float:
        """The lesson counted on its side, and its rate scaled so each side carries half of all lessons.

        Intention: lessons are counted one each, whatever their rate (the
        rate is how wrong the pair was on the piece, and stays as it is
        within a side); the count includes this lesson, so a side's first
        lesson is scaled by what has been taught in all and no more.
        Measured this way (build log 243).
        """
        if is_it:
            self.is_it += 1.0
        else:
            self.is_not += 1.0
        side = self.is_it if is_it else self.is_not
        return max(0.0, float(rate)) * (self.is_it + self.is_not) / (2.0 * side)

    def kept(self) -> list:
        """Intention: the two counts, to be saved with the pair."""
        return [self.is_it, self.is_not]

    @classmethod
    def restore(cls, kept) -> "Balance | None":
        """Intention: saved counts back; nothing saved gives no balance."""
        if not kept:
            return None
        return cls(float(kept[0]), float(kept[1]))
