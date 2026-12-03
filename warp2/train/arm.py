# WARP3/warp2/train/arm.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/arm.py
#  Used by   : warp2/train/runner.py (which arm this training round is in).
#  Uses      : warp2/settings.py, warp2.util (sha256_hex); stdlib random.
#  Description:
#    Whether a training round uses the weights that were worked out, or the
#    same weights attached to the wrong examples. One is the treatment; the
#    other is the placebo, and without it nobody can say the weighting did
#    anything.
#  User intention (Andrew, 2026-09-11):
#    Asked directly whether to build this with a control arm, he chose to.
#
#    WHY IT IS WORTH THE COST. arXiv 2607.12962 is a preregistered,
#    placebo-controlled evaluation of exactly this idea — learned
#    error-conditioned self-repair on frozen 0.5-1.5B code models — and it
#    found fine-tuning adapters on error examples was an EIGHT-EIGHT TIE with
#    the baseline (p = 1.0), while a randomised derangement placebo did
#    slightly better at ten unlocks. Its conclusion: "superiority attributable
#    to error content was not confirmed in either the prompt channel or the
#    small-data weight channel" — the gains are form, not content. Andrew's
#    models are 4B and 9B, which is between that study's scale and FGit's
#    6.7-7B, where weighting did work. Nobody can say from the outside which
#    side of that line this machine is on. This is how it finds out on its own
#    evidence rather than on a paper's.
#
#    A DERANGEMENT, NOT RANDOM NUMBERS. The control has to have the same
#    weights, the same mean, the same spread and the same shape — everything
#    except which example each weight lands on. Random weights would test
#    "weights versus no weights"; a derangement tests the only thing in
#    question, which is whether the READING behind each weight is about the
#    example it was computed for. Every weight moves: no example keeps its own.
# ============================================================================
from __future__ import annotations

import random

from warp2.settings import fraction
from warp2.util import sha256_hex

LIVE = "live"
CONTROL = "control"

# How many rounds are controls. A quarter: enough rounds to compare over a few
# weeks of running, while three rounds in four still spend their training on
# the weighting that is meant to help. Set to 0 to stop measuring and just use
# the weights; set to 0.5 for the fastest answer and the slowest learning.
CONTROL_SHARE = fraction("WARP3_CONTROL_SHARE", 0.25, minimum=0.0)

# How hard to try for a derangement before settling for a rotation. A seeded
# shuffle lands on a derangement about a third of the time, so twenty tries
# fail about once in three billion — and the fall-back is exact anyway.
TRIES = 20


def _roll(seed: str) -> float:
    """A number in [0, 1) from a piece of text, the same one every time.

    Intention: THE SAME ROUND IS ALWAYS IN THE SAME ARM. Rolling a die would
    make a rerun of one round a different experiment from the round itself,
    and there would be no way to check a result by repeating it.
    """
    return int(sha256_hex(str(seed).encode("utf-8"))[:12], 16) / float(1 << 48)


def derange(count: int, seed: str) -> list:
    """An ordering in which nothing keeps its own place.

    Intention: a rotation is a derangement and would do, but it keeps every
    example's neighbour, so a corpus sorted by anything at all would hand each
    example a weight computed for something very like it — a placebo that is
    half the treatment. A shuffle breaks that; the rotation is only the
    fall-back for when the shuffle will not oblige.
    """
    count = int(count)
    if count < 2:
        return list(range(max(0, count)))
    dice = random.Random(str(seed))
    for _ in range(TRIES):
        order = list(range(count))
        dice.shuffle(order)
        if all(order[at] != at for at in range(count)):
            return order
    return [(at + 1) % count for at in range(count)]


class Arm:
    """Which arm a training round is in, and the weights that follow from it."""

    def __init__(self, share: float = -1.0) -> None:
        """Intention: keep the share of rounds that go to the control arm, using the file default when none is given."""
        self.share = float(CONTROL_SHARE if share < 0 else share)

    def which(self, seed: str, count: int = 2) -> str:
        """Treatment or placebo for this round.

        Intention: fewer than two examples cannot be deranged, so such a round
        is live whatever the roll. Saying "control" and then not moving
        anything would put a treatment round in the placebo's results, which
        is the one failure that makes the whole measurement lie.
        """
        if int(count) < 2 or self.share <= 0.0:
            return LIVE
        return CONTROL if _roll(seed) < self.share else LIVE

    def apply(self, weights, seed: str) -> dict:
        """The weights this round will actually train with, and which arm it is.

        Intention: one call, because the arm and the weights must be decided
        together from one seed. Deciding them apart is how a run ends up
        recorded as a control while having trained on the live weights.
        """
        weights = [float(one) for one in (weights or ())]
        arm = self.which(seed, count=len(weights))
        if arm == LIVE:
            return {"arm": LIVE, "weights": weights, "seed": str(seed),
                    "moved": 0}
        order = derange(len(weights), seed)
        return {"arm": CONTROL, "weights": [weights[at] for at in order],
                "seed": str(seed), "moved": len(weights)}
