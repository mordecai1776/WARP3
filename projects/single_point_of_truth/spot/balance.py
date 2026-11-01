# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/balance.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/balance.py
#  Used by   : train.py (per-step loss weighting), gui.py (readout), tests.
#  Uses      : (stdlib) math. NO torch, NO numpy — pure scalar math so the
#              whole mechanism is testable without a GPU or a training run.
#  Description:
#    THE FLUID BALANCE. Both sides are weighted: the truth's footprint is the
#    POSITIVE side; the random background around it AND the whole random void
#    canvas are the NEGATIVE side. Background outnumbers footprint about 6:1,
#    which made "say -1 everywhere" very nearly optimal — the collapse we
#    measured, parked at exactly the area-weighted best constant (-0.72).
#
#    Two layers, both continuous:
#
#    1. INVERSE-FREQUENCY BASE. Weights come from the ACTUAL positive fraction
#       of each batch, recomputed every step. Nothing is hardcoded: when the
#       truth lands large the weights relax on their own, when it lands small
#       they tighten on their own. The design removes the need for the limit
#       rather than imposing one.
#
#    2. TENSION. A scalar in [0,1] that rises when the model is STUCK and
#       loosens as it trains. Stuckness is read from the spatial spread of the
#       score map: a collapsed model emits one constant value (spread 0), a
#       working model varies across the picture. Tension drives an ANTI-COLLAPSE
#       term that pushes the map to develop spread, and releases as it does.
#
#       Tension must NOT ride the class weights. That was tried and measured:
#       lifting the positive side to 14x moved the best constant from -0.72 to
#       +0.60 and the model simply followed it — the basin was relocated, not
#       removed. A constant can always sit wherever the weighting favours.
#       Collapse is not an imbalance problem; it is the map being CONSTANT, so
#       the fluid response has to push against constancy itself.
#
#       Inverse frequency alone already does the class half of the job: with
#       both sides balanced the best constant sits at exactly 0.0, which scores
#       the WORST possible weighted loss, so any real structure beats it.
#
#    Both layers move by exponential gradient, never in chunks or steps. The
#    weights carry mean 1.0 over the batch, so balancing the two sides changes
#    the BALANCE of the gradient without changing its overall size — the
#    effective learning rate stays where the config put it. The anti-collapse
#    term is likewise self-cancelling: it reaches zero the moment the map has
#    enough spread, so a model that is working is never dragged by it.
#  User intention (Andrew 2026-07-25):
#    "We should weight both sides. The random image and the random background
#    as negative and the image as positive. We will just have the weights
#    increase if it gets stuck and loosen as it trains. This should be a fluid
#    system."
# ============================================================================
from __future__ import annotations

import math


class FluidBalance:
    """Carries the tension between steps and hands back the two weights."""

    def __init__(self, cfg):
        self.gain = float(getattr(cfg, "balance_tension_gain", 3.0))
        self.ema = float(getattr(cfg, "balance_tension_ema", 0.02))
        self.scale = float(getattr(cfg, "balance_spread_scale", 0.05))
        # Start at full tension: every model begins collapsed (a fresh net
        # emits near-constant output), so the push should be there from the
        # first step and relax as the model earns it — not the reverse.
        self.tension = 1.0
        self.spread = 0.0

    def observe(self, map_spread: float) -> None:
        """Feed the score map's spatial spread; tension follows it smoothly.

        exp(-spread/scale) is 1.0 at total collapse and decays toward 0 as the
        map develops structure. The EMA makes the response gradual, so a single
        lucky batch cannot dump the tension and a single flat batch cannot
        slam it back on.
        """
        s = max(0.0, float(map_spread))
        self.spread = s
        target = math.exp(-s / max(1e-9, self.scale))
        self.tension += self.ema * (target - self.tension)
        self.tension = min(1.0, max(0.0, self.tension))

    def weights(self, positive_fraction: float):
        """(w_pos, w_neg) for this batch. Mean weight over the batch is 1.0.

        Guarded at both ends: a batch with no footprint at all (pure void) or
        one entirely covered has no minority to protect, so the weights fall
        back to 1:1 instead of dividing by zero.
        """
        p = float(positive_fraction)
        if not (1e-6 < p < 1.0 - 1e-6):
            return 1.0, 1.0
        # Pure inverse frequency, mean weight 1.0. Tension deliberately does
        # NOT appear here — see the header. This pair puts the best constant at
        # 0.0, where it scores the worst possible loss.
        return 1.0 / (2.0 * p), 1.0 / (2.0 * (1.0 - p))

    def anti_collapse_coefficient(self) -> float:
        """Just the coefficient (gain x tension). The SHORTFALL is computed in
        the training loop against a live tensor so the term is differentiable —
        this returns the fluid part only."""
        return self.gain * self.tension

    def anti_collapse(self, map_spread: float) -> float:
        """Coefficient x shortfall — the push against constancy, in [0, inf).

        Returns how hard to penalise a flat map RIGHT NOW: the tension times
        how far the spread falls short of where it should be. Zero once the map
        has enough structure, so a working model is never dragged by it. The
        caller multiplies this into the loss (spot/train.py) — kept as a scalar
        here so the whole mechanism stays torch-free and testable.
        """
        shortfall = max(0.0, self.scale - max(0.0, float(map_spread)))
        return self.gain * self.tension * shortfall

    def state(self) -> dict:
        return {"balance_tension": round(self.tension, 4),
                "map_spread": round(self.spread, 5),
                "anti_collapse": round(self.anti_collapse(self.spread), 5)}


def best_constant(positive_fraction: float) -> float:
    """The score a collapsed model parks at, for reference/diagnosis.

    With targets +1 on the footprint and -1 elsewhere, the constant minimizing
    squared error is 2p-1. Observing the model sitting here IS the collapse
    signature — it is how the trivial basin was identified.
    """
    return 2.0 * float(positive_fraction) - 1.0
