# Path: APEX/MiniAPEX/src/miniapex/self_trainer.py
#
# Used by: MiniAPEX/src/miniapex/concept_trainer.py, trainer.py
# Uses:    model.py (ConceptLoop, ApexSystem — for gate output shape)
#          torch (EMA computation, BCE loss)
#
# Description:
#   SelfTrainer: generates soft training targets from the network's own confident
#   gate outputs. When the network produces a consistent gate pattern for an item
#   across several passes, that pattern becomes a soft BCE target for the next
#   training step on that item.
#
#   This is the self-training loop: the network refines its own representations
#   without requiring external labels for the concept gate layer.
#
# User Intention Notes:
#   "The network can use its own output as a training target."
#   The mechanism: EMA of gate outputs per item. Confidence = how far the EMA
#   has moved from 0.5 (uncertain center). High-confidence EMAs become soft targets.
#   The soft-target loss is added as an auxiliary term in concept training.
#
# Design — Clean:
#   SelfTrainer holds no references to the model's parameters — it only reads
#   gate outputs (detached from the computation graph) and returns a loss tensor.
#   No gradient flows through the EMA itself.
# Design — Adaptive:
#   EMA alpha controls how quickly the target tracks the network's evolving state.
#   confidence_threshold gates which items generate a soft target — low-confidence
#   items (network still deciding) don't produce targets and don't generate loss.
# Design — Smooth:
#   Confidence is computed as a continuous measure: `2 * |ema - 0.5|` ∈ [0, 1].
#   The auxiliary loss weight scales by that confidence, so fully-certain items
#   contribute full weight and half-uncertain items contribute half weight.
#   No threshold gates the loss weight — confidence IS the weight.

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import torch
import torch.nn.functional as F
from torch import Tensor

if TYPE_CHECKING:
    pass  # no runtime model import needed; caller passes gate tensors directly

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# SelfTrainer
# ---------------------------------------------------------------------------

class SelfTrainer:
    """Generate soft concept-gate targets from the network's own EMA outputs.

    Intention: let the network teach itself. When the network is consistently
    confident about how a concept should fire on an item, use that confidence
    as a soft learning signal — no external label needed.

    Usage::

        self_trainer = SelfTrainer(num_concepts=32, alpha=0.9)

        # During training, after each forward pass:
        gates = concept_loop(v)[1]["uncertainty"]  # or gate tensor from forward
        # (or capture gates from inside the loop — see update() docstring)
        self_trainer.update(item_ids, gates)

        # Compute self-training auxiliary loss:
        loss_self = self_trainer.loss(item_ids, gates)
        total_loss = main_loss + self_weight * loss_self

    The EMA accumulates across passes. Loss is zero until confidence crosses the
    threshold (default: no threshold — confidence IS the weight continuously).
    """

    def __init__(
        self,
        num_concepts: int,
        *,
        alpha: float = 0.9,
        confidence_threshold: float = 0.0,
        aux_weight: float = 0.1,
    ) -> None:
        # Intention: num_concepts = ConceptLoop.K_total (include ghost slots).
        # Why: ghost slots start at gate~0; their EMA stays near 0.5 (uncertain)
        #   and never generates confident soft targets — they are naturally excluded
        #   without any explicit masking logic.
        self.K = num_concepts
        self.alpha = alpha  # EMA decay: higher = slower to track, smoother target

        # Intention: confidence_threshold gates which items produce a soft target.
        # Why: setting it to 0.0 (default) means all items generate a loss term,
        #   weighted continuously by confidence. Setting it higher (e.g., 0.7)
        #   restricts targets to only very confident items.
        # Adaptive: raise at runtime as the network matures and confidence grows.
        self.confidence_threshold = confidence_threshold

        # Intention: aux_weight scales the soft-target loss relative to main loss.
        # Why: self-training is a secondary signal; it should not overwhelm the
        #   primary reconstruction or specialization loss.
        # Smooth: aux_weight * confidence_weight(item) is the effective scale per item.
        self.aux_weight = aux_weight

        # Intention: per-item EMA of gate outputs.
        # Why: EMA is the simplest continuous running estimate of the network's
        #   stable output for each item. In-memory only — no disk persistence needed
        #   because the EMA is rebuilt from training data each session.
        # Clean: keyed by item_id string; grows only as items are seen.
        self._ema: dict[str, Tensor] = {}

    # ------------------------------------------------------------------
    # Core operations
    # ------------------------------------------------------------------

    def update(self, item_ids: list[str], gates: Tensor) -> None:
        """Update the EMA for each item with the current forward-pass gate outputs.

        Intention: accumulate the network's gate behavior over multiple passes so
        we can identify stable (confident) firing patterns.

        gates: (B, K) tensor of gate values ∈ [0, 1] from ConceptLoop forward.
        Must be DETACHED from the computation graph before passing here — the EMA
        is a running statistic, not a differentiable variable.

        Clean: update() and loss() are separate — update accumulates, loss computes.
        Caller controls when each is called.
        """
        gates_d = gates.detach()
        B = gates_d.shape[0]
        if B != len(item_ids):
            raise ValueError(f"item_ids length {len(item_ids)} != gates batch size {B}")

        for i, iid in enumerate(item_ids):
            g = gates_d[i].float()  # (K,)
            if iid not in self._ema:
                # Intention: initialize EMA at 0.5 (maximum uncertainty).
                # Why: starting at 0.5 means the first real gate output immediately
                #   pulls the EMA away from center — fast initial convergence.
                # Smooth: 0.5 is the center of [0,1]; it produces confidence=0.0,
                #   so no soft target is generated until at least one update has occurred.
                self._ema[iid] = torch.full_like(g, 0.5)
            self._ema[iid] = self.alpha * self._ema[iid] + (1.0 - self.alpha) * g

    def loss(self, item_ids: list[str], gates: Tensor) -> Tensor:
        """Compute the soft-target BCE loss for a batch of items.

        Intention: items whose EMA is far from 0.5 (confident) generate a loss
        that pulls current gate outputs toward that stable target.
        Items near 0.5 (uncertain) contribute negligible loss.

        gates: (B, K) — current forward-pass gate outputs (live, with gradient).
        Returns a scalar loss tensor (requires grad via gates).

        Smooth: loss weight = confidence = 2 * |ema - 0.5|, continuous ∈ [0, 1].
        No threshold step: confidence IS the per-item weight on the BCE term.
        """
        B, K = gates.shape
        if B != len(item_ids):
            raise ValueError(f"item_ids length {len(item_ids)} != gates batch size {B}")

        total_loss = gates.new_zeros(1)
        contributing = 0

        for i, iid in enumerate(item_ids):
            if iid not in self._ema:
                # No EMA yet for this item — skip.
                continue

            ema = self._ema[iid].to(gates.device)  # (K,)

            # Intention: confidence = how far the EMA has moved from 0.5 (center).
            # Why: a gate EMA near 1.0 or 0.0 means the network consistently fires
            #   or suppresses that concept — confidence is high. Near 0.5 = uncertain.
            # Smooth: 2 * |ema - 0.5| maps [0, 1] → [0, 1] continuously, peaking
            #   at 1.0 when ema is at either extreme.
            confidence = 2.0 * (ema - 0.5).abs()  # (K,) ∈ [0, 1]

            if confidence.max().item() < self.confidence_threshold:
                # Intention: skip items where no concept is confident enough.
                # Why: forcing the network to match an uncertain EMA adds noise.
                # Adaptive: threshold=0.0 (default) means always compute loss;
                #   a non-zero threshold filters out genuinely undecided items.
                continue

            # Soft target = EMA (already detached from the graph).
            # BCE loss per concept, weighted by confidence.
            # Intention: confident concepts drive the loss; uncertain ones add ~0.
            # Smooth: the weight is continuous — no on/off per concept.
            bce = F.binary_cross_entropy(
                gates[i],  # current gate (live, differentiable)
                ema.clamp(1e-6, 1.0 - 1e-6),  # soft target (detached)
                weight=confidence,  # confidence weight per concept
                reduction="mean",
            )
            total_loss = total_loss + bce
            contributing += 1

        if contributing == 0:
            return gates.new_zeros(1, requires_grad=False)

        # Intention: average over contributing items so loss scale is independent
        #   of batch size and the fraction of confident items.
        return (total_loss / contributing) * self.aux_weight

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def confidence_stats(self, item_ids: list[str] | None = None) -> dict:
        """Summary of current EMA confidence distribution.

        Intention: management reports need to know if self-training is active
        and how many items are generating meaningful soft targets.
        """
        ids = item_ids if item_ids is not None else list(self._ema.keys())
        if not ids:
            return {"items_tracked": 0, "mean_confidence": 0.0, "max_confidence": 0.0}

        confidences = []
        for iid in ids:
            if iid in self._ema:
                c = float((2.0 * (self._ema[iid] - 0.5).abs()).mean())
                confidences.append(c)

        if not confidences:
            return {"items_tracked": len(self._ema), "mean_confidence": 0.0, "max_confidence": 0.0}

        return {
            "items_tracked": len(self._ema),
            "mean_confidence": sum(confidences) / len(confidences),
            "max_confidence": max(confidences),
            "items_above_threshold": sum(
                1 for c in confidences if c >= self.confidence_threshold
            ),
        }

    def clear(self) -> None:
        """Reset all EMA state.

        Intention: call between training phases when concept assignments change
        substantially (e.g., after a large discovery growth event that remaps slots).
        Why: stale EMAs from a previous slot assignment would generate incorrect
        soft targets for the new pair in that slot.
        Clean: full reset is safer than partial update after structural changes.
        """
        self._ema.clear()
        log.info("self_trainer: EMA state cleared (%d items flushed)", len(self._ema))
