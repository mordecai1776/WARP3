# WARP2/projects/behemoth_eye/pairs/inverse_share.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/inverse_share.py
#  Used by   : pairs/pop_pair.py; the Eye (space_pair.py, tensegrity).
#  Uses      : torch; (stdlib) math.
#  Description:
#    How much the negative network's reversed output counts in the pair's
#    output, set on the fly while it trains. Several amounts are tried side by
#    side on every batch BEFORE the pair learns from it; each amount's record
#    of how well it did is kept; the amount used is the amounts weighted by
#    those records. The better the reversed negative has done, the more it
#    counts; if it hurts, it fades. It stays under the normal network's own
#    weight, and a batch whose loss is not a number is refused (2026-10-09).
#  User intention (Andrew, 2026-09-19):
#    "have the negative output the inverse of those nodes weighted to how well
#    the entire set up had done previously. The negative network is trained on
#    the world so the better the system does the more likely its inverse is
#    the right answer." "give the negative a multiple output system to where
#    we can test the amount that is changed" and "have the negative weights
#    self adjusted and weighted on the fly as it goes with the multiple output
#    during training."
# ============================================================================
"""The negative side's share of a pair's output, tested and set as it trains."""
from __future__ import annotations

import math

import torch

# Intention: where the share starts — less than the normal network's one,
# because an untrained negative has earned nothing yet (Andrew: "weighted less").
START = 0.25

# Intention: the amounts tried each batch, as multiples of the share in use.
# Around the current value on both sides, so the share can move either way.
TRIED = (0.5, 0.75, 1.0, 1.5, 2.0)

# Intention: how fast each amount's record follows new batches. A record over
# roughly the last ten batches: steady, but still "as it goes".
RECORD_RATE = 0.1

# Intention: the share never reaches exactly nought, so it can always grow back.
FLOOR = 0.01

# Intention (2026-10-09, fix 4.3, check C2): the normal network's own weight
# in the pair's output. The negative is "weighted less" (Andrew, 2026-09-19),
# so its share stays under this — it ran to 1e24 with nothing above it.
CEILING = 1.0


def held(amount: float) -> float:
    """Intention: an amount kept between the floor and just under the normal network's weight."""
    return min(max(FLOOR, float(amount)), CEILING - FLOOR)


def combine(normal_logits: torch.Tensor, inverse_logits: torch.Tensor, share: float) -> torch.Tensor:
    """The pair's output: the normal network plus the negative network reversed, scaled by `share`.

    Intention: reversing the inverse network's output turns "what it is not"
    back into "what it is"; nothing else is mixed in.
    """
    return normal_logits - float(share) * inverse_logits


class InverseShare:
    """The amount in use, and each tried amount's record of how well it did."""

    def __init__(self, share: float = START) -> None:
        """Intention: every tried amount starts with no record, which is an even one."""
        self.share = held(share)
        self.records = [None] * len(TRIED)
        self.batches = 0

    def tried(self) -> list:
        """Intention: the amounts this batch tests, all around the one in use."""
        return [held(self.share * f) for f in TRIED]

    def test(self, normal_logits: torch.Tensor, inverse_logits: torch.Tensor,
             spread: torch.Tensor) -> dict:
        """Score every tried amount on a batch the pair has not learned yet, then move the share.

        Intention: each amount's loss against what the batch really is goes
        into its record. The new share is every tried amount weighted by how
        well its record says it does — a smooth move, never a jump to one.
        """
        amounts = self.tried()
        # Intention (2026-10-02, measured on the live run): THE THREE ARE
        # BROUGHT TOGETHER on the normal network's device first. The master's
        # practice (eye/master_practice.py) failed on every turn with "cuda:0
        # and cpu" here — the two networks of a pair, or the batch, need not
        # sit on the same device. Moving a tensor to where it already is does
        # nothing, so on one device this changes nothing.
        where = normal_logits.device
        target = spread.float().to(where)
        normal_logits = normal_logits.float()
        inverse_logits = inverse_logits.float().to(where)
        losses = [float(-(target * torch.log_softmax(combine(normal_logits, inverse_logits, amount), dim=1))
                        .sum(dim=1).mean()) for amount in amounts]
        # Intention (2026-10-09, fix 4.3): a batch whose loss is not a number
        # teaches nothing about the share and is refused whole — one NaN was
        # folded into every record and pinned the share at its floor for good.
        if not all(math.isfinite(v) for v in losses):
            return {"share": round(self.share, 4), "tried": [round(a, 4) for a in amounts],
                    "refused": "a loss that is not a number"}
        # Intention (2026-10-09, fix 4.3): each multiplier's record is how much
        # better or worse it did than the others ON THE SAME BATCH. A record of
        # its raw loss went on counting after the share had moved, so the
        # "twice as much" slot that once did well kept doubling it.
        middle = sum(losses) / len(losses)
        for i, loss in enumerate(losses):
            before = self.records[i]
            self.records[i] = (loss - middle) if before is None else before + RECORD_RATE * (loss - middle - before)
        known = [r for r in self.records if r is not None]
        spread_of = (max(known) - min(known)) or 1e-6
        pulls = [math.exp(-(r - min(known)) / spread_of) for r in self.records]
        total = sum(pulls)
        self.share = held(sum(p * a for p, a in zip(pulls, amounts)) / total)
        self.batches += 1
        return {"share": round(self.share, 4), "tried": [round(a, 4) for a in amounts],
                "losses": [round(v, 4) for v in losses]}

    def says(self) -> dict:
        """Intention: where the share stands, for the journal and a person reading it."""
        return {"share": round(self.share, 4), "batches": self.batches,
                "records": [None if r is None else round(r, 4) for r in self.records]}

    def kept(self) -> dict:
        """Intention: enough to carry on exactly where it was."""
        return {"share": self.share, "records": list(self.records), "batches": self.batches, "relative": True}

    @classmethod
    def restore(cls, kept: dict | None) -> "InverseShare":
        """Intention: a pair saved before this existed starts at the beginning."""
        share = float((kept or {}).get("share", START))
        made = cls(share if math.isfinite(share) else START)
        records = list((kept or {}).get("records") or [])
        # Intention (2026-10-09, fix 4.3): a record that is not a number, or
        # one saved as a raw loss before records became relative, starts over.
        if len(records) == len(TRIED) and (kept or {}).get("relative") \
                and all(r is None or math.isfinite(float(r)) for r in records):
            made.records = records
        made.batches = int((kept or {}).get("batches", 0))
        return made
