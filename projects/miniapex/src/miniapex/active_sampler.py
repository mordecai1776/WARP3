# Path: APEX/MiniAPEX/src/miniapex/active_sampler.py
#
# Used by: MiniAPEX/src/miniapex/concept_trainer.py, trainer.py
# Uses:    training_pressure.py (ActiveTrainingPressure, ItemPressure)
#          torch.utils.data (DataLoader, WeightedRandomSampler, Dataset)
#
# Description:
#   ActiveSampler: wires ActiveTrainingPressure weights into a PyTorch DataLoader.
#   Items the network is uncertain about, consistently wrong on, or recently
#   discovering new structure from are drawn proportionally more often in training.
#
#   Closes the gap: training_pressure.py tracks per-item weights but nothing
#   uses those weights to shape which items appear in training batches.
#
# User Intention Notes:
#   "Items the network is uncertain about should appear more often in training."
#   This is the active/grok sampling layer. The sampler re-reads pressure weights
#   at the start of each epoch so pressure updates from the previous pass are
#   felt immediately — no delay, no stale sampling.
#
# Design — Clean:
#   Sampler is stateless between epochs: weights are re-derived each call to
#   make_loader(). No internal cache that could diverge from pressure state.
# Design — Adaptive:
#   When an item has no pressure record (new or unseen), it falls back to
#   base_weight (1.0). So new items are seen at the baseline rate until the
#   network has processed them and assigned them a real pressure.
# Design — Smooth:
#   WeightedRandomSampler draws items proportionally to their weight (a
#   continuous real number), not in discrete priority tiers. A weight of 2.5
#   means the item is ~2.5× more likely to appear than a weight-1.0 item —
#   no thresholds, no buckets.

from __future__ import annotations

import logging
from typing import Sized

import torch
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler

from miniapex.training_pressure import ActiveTrainingPressure

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Sampler class
# ---------------------------------------------------------------------------

class ActiveSampler:
    """Wraps a dataset with pressure-weighted sampling for a DataLoader.

    Intention: training time is spent where it matters most — items the network
    is uncertain about, persistently wrong on, or recently discovering new
    structure from.

    Usage::

        pressure = ActiveTrainingPressure()
        sampler = ActiveSampler(dataset, pressure, item_ids=my_item_ids)

        # Each epoch:
        loader = sampler.make_loader(batch_size=32, num_workers=4)
        for batch in loader:
            ...
            # After each batch, update pressure:
            pressure.update(item_id, loss=..., accuracy=..., confidence=...)

    The make_loader() call re-reads all weights from pressure at that moment,
    so weights updated during epoch N are reflected in epoch N+1 immediately.
    """

    def __init__(
        self,
        dataset: Dataset,
        pressure: ActiveTrainingPressure,
        *,
        item_ids: list[str] | None = None,
        default_weight: float | None = None,
    ) -> None:
        # Intention: dataset must be the ground truth; sampler just changes draw order.
        # Why: the sampler never copies or mutates the dataset — it only controls
        #   which indices are drawn, and how often.
        self.dataset = dataset
        self.pressure = pressure

        # Intention: item_ids maps dataset index → pressure item_id.
        # Why: pressure tracks items by string ID; DataLoader uses integer indices.
        #   If not provided, we use str(index) as the ID convention.
        # Clean: the caller owns the ID list; we just read it.
        if item_ids is not None:
            if len(item_ids) != len(dataset):  # type: ignore[arg-type]
                raise ValueError(
                    f"item_ids length {len(item_ids)} != dataset length {len(dataset)}"
                )
            self.item_ids: list[str] = list(item_ids)
        else:
            n = len(dataset)  # type: ignore[arg-type]
            self.item_ids = [str(i) for i in range(n)]

        # Intention: default_weight is used for items not yet in the pressure store.
        # Why: new items have no pressure record; they should appear at baseline
        #   frequency until the network has seen and evaluated them.
        # Adaptive: defaults to pressure.base_weight so new items blend with the
        #   base sampling rate naturally.
        self.default_weight = default_weight if default_weight is not None else pressure.base_weight

    # ------------------------------------------------------------------
    # Core operation
    # ------------------------------------------------------------------

    def make_loader(
        self,
        batch_size: int,
        *,
        num_workers: int = 0,
        replacement: bool = True,
        pin_memory: bool = False,
        drop_last: bool = False,
    ) -> DataLoader:
        """Build a DataLoader with pressure-weighted sampling for one epoch.

        Intention: called at the start of each epoch to capture the latest weights.
        Why called each epoch (not once): pressure changes every batch; re-calling
        ensures the sampling distribution is always based on fresh data.

        replacement=True (default): items can be drawn multiple times per epoch.
        This allows high-pressure items to appear more than once in a single pass,
        which is how the pressure weighting actually increases exposure.

        Smooth: WeightedRandomSampler draws proportionally to weight — no tiers,
        no bins, no threshold logic. A weight of 3.0 means ~3× draws, continuously.
        """
        weights = self._compute_weights()
        n = len(self.dataset)  # type: ignore[arg-type]

        # Intention: num_samples = n keeps epoch "length" consistent with unweighted
        #   training (same number of gradient steps per epoch), just with different
        #   item frequencies.
        sampler = WeightedRandomSampler(
            weights=weights,
            num_samples=n,
            replacement=replacement,
        )

        loader = DataLoader(
            self.dataset,
            batch_size=batch_size,
            sampler=sampler,
            num_workers=num_workers,
            pin_memory=pin_memory,
            drop_last=drop_last,
        )
        log.debug(
            "active_sampler: built loader — %d items, w̄=%.3f, w_max=%.3f, batch=%d",
            n,
            float(sum(weights) / max(len(weights), 1)),
            float(max(weights)),
            batch_size,
        )
        return loader

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _compute_weights(self) -> list[float]:
        """Derive per-item sampling weights from the pressure store.

        Intention: fresh read of pressure weights at loader construction time.
        Why: pressure is updated every batch; stale weights from a cached list
        would defeat the purpose of the active sampler.

        Items not in the pressure store receive self.default_weight.
        """
        pressure_weights = self.pressure.weights()  # dict[item_id → weight]
        weights: list[float] = []
        for iid in self.item_ids:
            w = pressure_weights.get(iid, self.default_weight)
            # Intention: clamp below at a small positive value.
            # Why: WeightedRandomSampler requires all weights > 0.
            #   A weight of exactly 0 would permanently exclude the item — that
            #   would be a hard cutoff, violating Adaptive. Floor at 1e-6 instead.
            weights.append(max(float(w), 1e-6))
        return weights

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def pressure_stats(self) -> dict:
        """Snapshot of current sampling weight distribution.

        Intention: single call for management reports and logging.
        Why: avoids exposing internals; summarizes weight distribution concisely.
        """
        weights = self._compute_weights()
        if not weights:
            return {"count": 0, "w_mean": 0.0, "w_max": 0.0, "w_min": 0.0}
        t = torch.tensor(weights)
        return {
            "count": len(weights),
            "w_mean": float(t.mean()),
            "w_max": float(t.max()),
            "w_min": float(t.min()),
            "w_std": float(t.std()),
        }
