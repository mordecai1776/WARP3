from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from torch import nn

from adaptive_layers.automation import AutomationRegistry, ControllerContext
from adaptive_layers.config import ExperimentConfig
from adaptive_layers.group_graph import EditProposal, GraphState, GroupSignals
from adaptive_layers.utils import now_iso

FactorTarget = tuple[str, str, float, float, bool]

# ---------------------------------------------------------------------------
# Module-level constants
# ---------------------------------------------------------------------------

# Rejection backoff base factor — each rejection doubles the wait, but the wait
# is proportional to the batch volume rather than a fixed cap, so it scales
# naturally with training speed.
_BACKOFF_STREAK_CAP: int = 6  # doublings before backoff stops growing (2^6 = 64×)

# ---------------------------------------------------------------------------
# Growth quality tracking
# ---------------------------------------------------------------------------

_DATASET_NUM_CLASSES: dict[str, int] = {
    "cifar10": 10,
    "cifar100": 100,
    "fashionmnist": 10,
    "mnist": 10,
    "svhn": 10,
}


def _num_categories_from_config(config: ExperimentConfig) -> int:
    """Number of categories actually trained on, derived from dataset + category_fraction."""
    base = _DATASET_NUM_CLASSES.get(config.data.dataset, 10)
    return max(1, int(base * config.data.category_fraction))


class GrowthQualityTracker:
    """Measures where a trial's growth trajectory sits between the smooth line and the chaos line.

    The smooth line (perfect):
        Groups converge toward the category count at a natural rate.
        - Total groups: exponential decay from initial count down to num_categories.
        - Final-level groups: sigmoid rise from 0 up to num_categories.

    The chaos line (random, no directed progress):
        - Total groups: stays at initial count — no consolidation ever fires.
        - Final-level groups: stays at 0 — nothing earns promotion.

    Quality score = (actual - chaos) / (smooth - chaos), two components:
        consolidation_quality: is the total group count converging downward?
        projection_quality:    are final-level groups rising toward category count?

    0.0 = chaos line, 1.0 = perfect smooth line, in-between = real model.
    Values above 1.0 are possible (ahead of the smooth schedule).
    """

    def __init__(
        self,
        num_categories: int,
        initial_total_groups: int,
        total_epochs: int,
        has_multiple_levels: bool = True,
    ) -> None:
        self.num_categories = max(1, num_categories)
        self.initial_total_groups = max(1, initial_total_groups)
        self.total_epochs = max(1, total_epochs)
        self.has_multiple_levels = has_multiple_levels
        # History: (epoch, quality, consolidation_quality, projection_quality)
        self._history: list[tuple[int, float, float, float]] = []
        # Running peak of observed group count.  Systems grow before they
        # consolidate: the chaos line is "never consolidate, just keep growing",
        # so the chaos baseline must be the highest group count we've ever seen
        # — not the initial count, which will be surpassed in the growth phase.
        self._peak_groups: int = self.initial_total_groups

    def smooth_total_groups(self, epoch: int) -> float:
        """Smooth-line target for total group count at this epoch.

        Uses the running peak rather than the initial count as the upper anchor
        so the smooth line stays meaningful after the growth phase.
        """
        t = min(1.0, epoch / self.total_epochs)
        decay = math.exp(-3.0 * t)
        peak = float(self._peak_groups)
        return self.num_categories + (peak - self.num_categories) * decay

    def smooth_final_level_groups(self, epoch: int) -> float:
        """Smooth-line target for final-level group count at this epoch."""
        if not self.has_multiple_levels:
            # Single-level: final level IS the total level; use same convergence curve.
            return self.smooth_total_groups(epoch)
        t = min(1.0, epoch / self.total_epochs)
        # Sigmoid centred at t=0.35 — most promotion should happen in first half of training.
        s = 1.0 / (1.0 + math.exp(-8.0 * (t - 0.35)))
        return self.num_categories * s

    def compute_quality(
        self,
        epoch: int,
        actual_total_groups: int,
        actual_final_level_groups: int,
    ) -> tuple[float, float, float]:
        """Return (quality, consolidation_quality, projection_quality).

        Each component is in [0, 1] anchored at chaos=0, smooth=1.
        """
        smooth_total = self.smooth_total_groups(epoch)
        smooth_final = self.smooth_final_level_groups(epoch)

        # ── Consolidation: total groups shrinking toward num_categories ──────
        # The chaos baseline is the running peak group count — the worst case
        # where merges never happen and the system only grows.  This handles
        # the common "grow then consolidate" trajectory where groups briefly
        # exceed initial_active_nodes before co-fire starts pulling them down.
        self._peak_groups = max(self._peak_groups, actual_total_groups)
        chaos_total = float(self._peak_groups)
        # Smooth target is anchored to the initial count (not the peak) so the
        # smooth line still represents an efficient grow-then-converge path from
        # the very beginning of training.
        denom_cons = chaos_total - smooth_total
        # Blend weight: 1.0 when denom_cons is large, tapers to 0 as denom_cons→0.
        # No hard cliff at 0.5 — the blend is continuous.
        _denom_weight = denom_cons / (denom_cons + 1.0)
        q_cons = _denom_weight * (chaos_total - actual_total_groups) / max(denom_cons, 1e-6) + (1.0 - _denom_weight) * 1.0

        # ── Projection: final-level groups rising toward num_categories ──────
        # Blend between ratio and a saturated score as smooth_final shrinks.
        _proj_weight = smooth_final / (smooth_final + 1.0)
        _ratio = min(actual_final_level_groups / max(smooth_final, 1e-6), 1.0)
        _saturated = (
            1.0 if actual_final_level_groups >= self.num_categories
            else float(actual_final_level_groups) / max(self.num_categories, 1)
        )
        q_proj = _proj_weight * _ratio + (1.0 - _proj_weight) * _saturated

        # Clamp both components to [0, 1].
        # > 1.0 means the trial is *ahead* of the smooth line — that's great,
        #   treat it as perfect (1.0) so the score doesn't misleadingly exceed 1.
        # < 0.0 means worse than the chaos line (e.g. groups grew) — floor at 0.
        q_cons = max(0.0, min(1.0, q_cons))
        q_proj = max(0.0, min(1.0, q_proj))

        quality = 0.5 * q_cons + 0.5 * q_proj
        self._history.append((epoch, quality, q_cons, q_proj))
        return quality, q_cons, q_proj

    def quality_trend(self, lookback: int = 3) -> float:
        """Linear slope of quality over the last N epochs.
        Positive = improving, negative = degrading.
        """
        recent = self._history[-lookback:]
        n = len(recent)
        if n < 2:
            return 0.0
        xs = list(range(n))
        ys = [q for _, q, _, _ in recent]
        x_mean = sum(xs) / n
        y_mean = sum(ys) / n
        num = sum((xi - x_mean) * (yi - y_mean) for xi, yi in zip(xs, ys))
        den = sum((xi - x_mean) ** 2 for xi in xs)
        return num / den if den > 1e-9 else 0.0

    def quality_criticality(self, threshold: float = 0.1, min_epochs: int | None = None) -> float:
        """Continuous criticality score: 0 = fine, 1 = fully sustained chaos trajectory.

        Fraction of recent epochs whose quality score fell below ``threshold``.
        No hard Boolean flip — callers react proportionally to the magnitude.
        """
        if min_epochs is None:
            min_epochs = max(15, self.total_epochs // 5)
        recent = self._history[-min_epochs:]
        if not recent:
            return 0.0
        below = sum(1 for _, q, _, _ in recent if q < threshold)
        return below / len(recent)


_FACTOR_TARGETS: dict[str, FactorTarget] = {
    "dead_wake_threshold": ("signals", "dead_wake_threshold", 0.0, 1.0, False),
    "dead_drop_threshold": ("signals", "dead_drop_threshold", 0.01, 0.5, False),
    "target_group_size": ("grouping", "target_group_size", 2.0, 24.0, True),
    "min_group_size": ("grouping", "min_group_size", 1.0, 12.0, True),
    "max_group_size": ("grouping", "max_group_size", 8.0, 64.0, True),
    "tightness": ("grouping", "tightness", 0.25, 0.9, False),
    "attention_weight": ("grouping", "attention_weight", 0.1, 0.95, False),
    "max_memberships_per_node": (
        "grouping",
        "max_memberships_per_node",
        1.0,
        6.0,
        True,
    ),
    "cofire_threshold": ("grouping", "cofire_threshold", 0.2, 0.85, False),
    "merge_threshold": ("grouping", "merge_threshold", 0.5, 0.99, False),
    "split_threshold": ("grouping", "split_threshold", 0.05, 0.65, False),
    "level_fanout": ("grouping", "level_fanout", 1.0, 6.0, True),
    "push_weight": ("signals", "push_weight", 0.0, 3.0, False),
    "pull_weight": ("signals", "pull_weight", 0.0, 3.0, False),
    "usage_weight": ("signals", "usage_weight", 0.0, 2.0, False),
    "dead_usage_weight": ("signals", "dead_usage_weight", 0.0, 2.0, False),
    "cofire_weight": ("signals", "cofire_weight", 0.0, 2.0, False),
    "signal_attention_weight": ("signals", "attention_weight", 0.0, 2.0, False),
    "novelty_weight": ("signals", "novelty_weight", 0.0, 2.0, False),
    "saturation_weight": ("signals", "saturation_weight", 0.0, 2.0, False),
    "redundancy_weight": ("signals", "redundancy_weight", 0.0, 2.0, False),
    "group_size_weight": ("signals", "group_size_weight", 0.0, 1.5, False),
    "idle_usage_pull": ("signals", "idle_usage_pull", 0.0, 2.0, False),
    "idle_attention_pull": ("signals", "idle_attention_pull", 0.0, 1.5, False),
    "node_pull_weight": ("signals", "node_pull_weight", 0.0, 2.0, False),
    "overlap_pull_weight": ("signals", "overlap_pull_weight", 0.0, 2.0, False),
    "ema_decay": ("signals", "ema_decay", 0.8, 0.99, False),
    "node_wake_threshold": ("signals", "node_wake_threshold", 0.0, 3.0, False),
    "promote_threshold": ("signals", "promote_threshold", 0.0, 3.0, False),
    "node_retire_threshold": ("signals", "node_retire_threshold", -3.0, -0.0, False),
    "demote_threshold": ("signals", "demote_threshold", -3.0, -0.0, False),
    "consensus_checks": ("signals", "consensus_checks", 1.0, 4.0, True),
    "promote_threshold_level_decay": ("signals", "promote_threshold_level_decay", 0.6, 1.0, False),
    "idle_pull_min_group_size": ("signals", "idle_pull_min_group_size", 1.0, 8.0, True),
    "base_cost": ("growth_penalty", "base_cost", 0.01, 0.25, False),
    "global_node_exponent": ("growth_penalty", "global_node_exponent", 1.0, 1.35, False),
    "level_node_exponent": ("growth_penalty", "level_node_exponent", 1.0, 1.25, False),
    "group_size_exponent": ("growth_penalty", "group_size_exponent", 1.0, 1.2, False),
    "group_exponent": ("growth_penalty", "group_exponent", 1.0, 1.25, False),
    "level_exponent": ("growth_penalty", "level_exponent", 1.0, 1.3, False),
    "cooldown_epochs": ("automation", "cooldown_epochs", 0.0, 1.0, True),
    "proposal_limit": ("automation", "proposal_limit", 1.0, 6.0, True),
    "accept_loss_increase": ("automation", "accept_loss_increase", 0.0, 0.5, False),
    "accept_accuracy_drop": ("automation", "accept_accuracy_drop", 0.0, 0.3, False),
    "grow_threshold": ("adaptive", "grow_threshold", 0.3, 1.0, False),
    "exclusivity_weight": ("signals", "exclusivity_weight", 0.0, 2.0, False),
    "class_coherence_weight": ("signals", "class_coherence_weight", 0.0, 2.0, False),
}

_GROWTH_SIGNAL_FACTORS = (
    "push_weight",
    "usage_weight",
    "dead_usage_weight",
    "cofire_weight",
    "signal_attention_weight",
    "novelty_weight",
    "saturation_weight",
    # NOTE: group_size_weight is intentionally NOT here — it drives both push (small groups)
    # and pull (large groups) and is therefore neutral with respect to overall growth pressure.
    # Suppressing it via growth-signal nudges would indiscriminately weaken size-balance.
    "class_coherence_weight",
)
_PULL_SIGNAL_FACTORS = (
    "pull_weight",
    "redundancy_weight",
    "idle_usage_pull",
    "idle_attention_pull",
    "node_pull_weight",
    "overlap_pull_weight",
    "exclusivity_weight",
)
_GROWTH_THRESHOLD_FACTORS = (
    "dead_wake_threshold",
    "node_wake_threshold",
    "promote_threshold",
)
_PRUNE_THRESHOLD_FACTORS = (
    "dead_drop_threshold",
    "node_retire_threshold",
    "demote_threshold",
)
_PENALTY_FACTORS = ("base_cost", "global_node_exponent", "level_node_exponent", "group_size_exponent", "group_exponent", "level_exponent")


@dataclass(slots=True)
class AdaptiveControllerState:
    # Cumulative lifetime counters
    grow_events: int = 0
    drop_events: int = 0
    split_events: int = 0
    merge_events: int = 0
    growth_suppressed_count: int = 0  # total epochs where growth was blocked by bank capacity
    reallocate_events: int = 0        # grow-via-swap reallocation events
    active_nodes: int = 0
    active_groups: int = 0
    active_levels: int = 0
    max_net_pressure: float = 0.0  # highest |net_pressure| seen across all groups/epochs
    min_gap_to_fire: float = float("inf")  # smallest gap remaining before any threshold was crossed
    # Per-epoch incremental counters (reset at the start of each end_of_epoch_events call).
    # These are written to metrics.jsonl so the GUI can chart adaptation activity per epoch.
    add_events_epoch: int = 0    # add_node edits in this epoch
    push_events_epoch: int = 0   # push_node edits in this epoch
    prune_events_epoch: int = 0  # prune_node edits in this epoch
    pull_events_epoch: int = 0   # pull_node edits in this epoch
    merge_events_epoch: int = 0  # merge_groups edits in this epoch
    split_events_epoch: int = 0  # split_group edits in this epoch
    max_net_pressure_epoch: float = 0.0   # max |net_pressure| across groups this epoch
    mean_net_pressure_epoch: float = 0.0  # mean |net_pressure| across groups this epoch
    # Growth quality scores — updated once per epoch by the GrowthQualityTracker.
    quality_score: float = 0.0          # combined [0,1]: 0=chaos, 1=smooth/perfect
    consolidation_quality: float = 0.0  # total groups converging toward category count
    projection_quality: float = 0.0    # final-level groups rising toward category count
    quality_trend: float = 0.0         # slope of quality over last 3 epochs


class StaticAdaptiveController:
    def __init__(self, config: ExperimentConfig, model: nn.Module) -> None:
        self.config = config
        self.model = model
        self.state = AdaptiveControllerState()

    def _update_static_state(self) -> None:
        if hasattr(self.model, "active_mask"):
            active_mask = self.model.active_mask
            self.state.active_nodes = int((active_mask > 0.5).sum().item())
            self.state.active_levels = int((active_mask.sum(dim=1) > 0).sum().item())
        if hasattr(self.model, "_build_graph_state"):
            state = self.model._build_graph_state()
            self.state.active_groups = len(state.groups)

    def startup_events(self) -> list[dict[str, Any]]:
        self._update_static_state()
        return [
            {
                "time": now_iso(),
                "type": "controller_initialized",
                "mode": "static_baseline",
                "adaptive_enabled": False,
                "message": "Static baseline controller active.",
            }
        ]

    def end_of_epoch_events(
        self,
        epoch: int,
        train_metrics: dict[str, float],
        val_metrics: dict[str, float],
    ) -> list[dict[str, Any]]:
        self._update_static_state()
        return []

    def end_of_batch_events(
        self,
        train_metrics: dict[str, float],
        val_metrics: dict[str, float],
    ) -> list[dict[str, Any]]:
        """No-op for the static controller."""
        return []

    def summary(self) -> dict[str, Any]:
        return {
            "grow_events": self.state.grow_events,
            "drop_events": self.state.drop_events,
            "active_nodes": self.state.active_nodes,
            "active_groups": self.state.active_groups,
            "active_levels": self.state.active_levels,
            "max_net_pressure": 0.0,
            "min_gap_to_fire": None,
        }


class GroupGraphAdaptiveController:
    """Drives structural adaptation of a ``PopUpGraphModel`` during training.

    Two entry points fire on different cadences:

    * ``end_of_batch_events`` — called after every training batch.  Runs
      merge/split review, nursery seeding, and grow/prune proposals using a
      non-destructive peek at the current graph state.  All changes that fit
      within the existing node bank are applied immediately via in-place mask
      edits.  An external rebuild (growing the bank or adding a level) is
      queued only when ``_spare_capacity`` hits zero.

    * ``end_of_epoch_events`` — called once per epoch after validation.  Calls
      ``consume_graph_state()`` to reset EMA accumulators, then runs the same
      three proposal passes over the full-epoch statistics.  Also drives factor
      self-tuning (``_adjust_factors``) and growth-quality tracking.

    Rebuild requests are communicated to the trainer via
    ``consume_rebuild_request()`` and applied between batches so training never
    stalls mid-batch.
    """

    def __init__(self, config: ExperimentConfig, model: nn.Module) -> None:
        self.config = config
        self.model = model
        self.state = AdaptiveControllerState()
        self.registry = AutomationRegistry()
        self.bundle = self.registry.build(config.automation)
        self.last_state = GraphState()
        self.pending_rebuild_request: dict[str, Any] | None = None
        # Per-group EMA-smoothed pressure.  Updated once per epoch so batch-level
        # noise doesn't pollute the signal.  The EMA itself is the consensus
        # mechanism — streak counters are not needed.
        self._pressure_ema: dict[str, float] = {}
        self._last_edit_epoch: dict[tuple[str, str], int] = {}
        # Nursery: tracks fledgling families by their anchor node ID.
        # key = anchor_node_id, value = epoch when the group was first seeded.
        # Groups graduate when cofire_strength crosses nursery_graduate_cofire;
        # they expire if they haven't formed within nursery_max_epochs.
        self._nursery: dict[str, int] = {}
        self._sentinel_add_groups_this_epoch: set[str] = set()
        self._sentinel_adds_this_epoch: int = 0
        self._current_epoch: int = 1
        self._counter_epoch: int = 0
        self._factor_baselines: dict[str, float] = {}
        self._factor_residuals: dict[str, float] = {}
        # Scan interval removed — state and proposals are rebuilt every batch.
        self._batch_rejection_until: dict[tuple[str, str, int, str], int] = {}
        self._batch_rejection_streaks: dict[tuple[str, str, int, str], int] = {}
        # Per-group EMA-smoothed suppression pressure.  Rises each blocked epoch,
        # decays when growth is unblocked.  When it crosses promote_threshold the
        # group's promote_pressure naturally brings a push_node proposal via the
        # normal signal path — no separate escalation counter needed.
        self._suppression_pressure: dict[str, float] = {}
        # Batch counter declared in __init__ so it is visible in state.
        self._batch_counter: int = 0
        # Growth quality tracker — lazily initialised on the first epoch so we
        # capture the actual starting group count rather than a config estimate.
        self._quality_tracker: GrowthQualityTracker | None = None

    def startup_events(self) -> list[dict[str, Any]]:
        return [
            {
                "time": now_iso(),
                "type": "controller_initialized",
                "mode": "group_graph",
                "adaptive_enabled": True,
                "message": (
                    "Grouped graph controller active with co-firing groups, "
                    "dead-node wake, and anchor push."
                ),
            }
        ]

    def _update_state_summary(self, state: GraphState) -> None:
        self.state.active_nodes = sum(1 for node in state.nodes.values() if node.active)
        self.state.active_groups = len(state.groups)
        self.state.active_levels = sum(1 for level in state.levels.values() if level.group_ids)

    def _apply_epoch_signals(self, signals: list[GroupSignals]) -> list[GroupSignals]:
        """Apply EMA smoothing to signals at epoch granularity and recompute pressures.

        The EMA itself is the consensus mechanism — a single spike barely moves
        it; sustained signal pushes it across the zero-crossing of each pressure
        function.  Streak counters are not needed and have been removed.
        """
        decay = self.config.signals.ema_decay
        active_ids = {s.group_id for s in signals}
        for gid in list(self._pressure_ema):
            if gid not in active_ids:
                del self._pressure_ema[gid]
        result: list[GroupSignals] = []
        for sig in signals:
            gid = sig.group_id
            ema = decay * self._pressure_ema.get(gid, 0.0) + (1.0 - decay) * sig.net_pressure
            self._pressure_ema[gid] = ema
            _ptl_decay = float(getattr(self.config.signals, "promote_threshold_level_decay", 1.0))
            _effective_promote_threshold = float(self.config.signals.promote_threshold) * (
                _ptl_decay ** sig.level
            )
            result.append(
                GroupSignals(
                    group_id=sig.group_id,
                    level=sig.level,
                    usage=sig.usage,
                    push=sig.push,
                    pull=sig.pull,
                    growth_penalty=sig.growth_penalty,
                    net_pressure=ema,
                    wake_pressure=ema - float(self.config.signals.node_wake_threshold),
                    promote_pressure=ema - _effective_promote_threshold,
                    retire_pressure=float(self.config.signals.node_retire_threshold) - ema,
                    demote_pressure=float(self.config.signals.demote_threshold) - ema,
                    wake_dead_pressure=sig.wake_dead_pressure,
                    metadata=sig.metadata,
                    dead_node_id=sig.dead_node_id,
                    dead_node_activity=sig.dead_node_activity,
                    swap_candidate_id=sig.swap_candidate_id,
                )
            )
        return result

    def _compute_batch_signals(self, signals: list[GroupSignals]) -> list[GroupSignals]:
        """Read-only EMA application for batch-level decisions.

        Reads the current epoch EMA without updating it (EMA is updated once per
        epoch by _apply_epoch_signals).  Recomputes continuous pressures from the
        EMA so the batch path uses the same smooth signal as the epoch path.
        """
        result: list[GroupSignals] = []
        for sig in signals:
            gid = sig.group_id
            ema = self._pressure_ema.get(gid, sig.net_pressure)
            _ptl_decay = float(getattr(self.config.signals, "promote_threshold_level_decay", 1.0))
            _effective_promote_threshold = float(self.config.signals.promote_threshold) * (
                _ptl_decay ** sig.level
            )
            result.append(
                GroupSignals(
                    group_id=sig.group_id,
                    level=sig.level,
                    usage=sig.usage,
                    push=sig.push,
                    pull=sig.pull,
                    growth_penalty=sig.growth_penalty,
                    net_pressure=ema,
                    wake_pressure=ema - float(self.config.signals.node_wake_threshold),
                    promote_pressure=ema - _effective_promote_threshold,
                    retire_pressure=float(self.config.signals.node_retire_threshold) - ema,
                    demote_pressure=float(self.config.signals.demote_threshold) - ema,
                    wake_dead_pressure=sig.wake_dead_pressure,
                    metadata=sig.metadata,
                    dead_node_id=sig.dead_node_id,
                    dead_node_activity=sig.dead_node_activity,
                    swap_candidate_id=sig.swap_candidate_id,
                )
            )
        return result

    def _cooldown_epochs(self) -> int:
        return max(
            0,
            int(getattr(self.config.automation, "cooldown_epochs", 0)),
            int(getattr(self.config.adaptive, "cooldown_epochs", 0)),
        )

    def _proposal_groups(self, proposal: Any) -> set[str]:
        groups = {str(proposal.group_id)}
        secondary_id = str(proposal.payload.get("target_group_id", ""))
        if secondary_id:
            groups.add(secondary_id)
        return groups

    def _cooldown_factor(self, proposal: Any, epoch: int) -> float:
        """Continuous cooldown: 1.0 = just edited this epoch, decays linearly to 0.

        Returns a value in [0, 1].  A factor of 1.0 means the group was edited
        in this exact epoch (hard block).  Anything below 1.0 is a partial
        cooldown — callers may still proceed; the factor appears in event logs
        so the downstream can see how much headroom remained.
        """
        last_epoch = self._last_edit_epoch.get((str(proposal.group_id), str(proposal.action)))
        if last_epoch is None:
            return 0.0
        cooldown = self._cooldown_epochs()
        if cooldown <= 0:
            return 0.0
        elapsed = epoch - last_epoch
        # Linear decay: 1.0 when elapsed=0 (same epoch), 0.0 when elapsed≥cooldown.
        return max(0.0, 1.0 - elapsed / cooldown)

    def _is_on_cooldown(self, proposal: Any, epoch: int) -> bool:
        """Hard gate: True only when the group was edited in this exact epoch.

        Partial cooldown (0 < factor < 1) is no longer a hard block — the
        factor value is recorded in events so callers can surface it without
        stopping the proposal.
        """
        return self._cooldown_factor(proposal, epoch) >= 1.0

    def _mark_edit_epoch(self, proposal: Any, epoch: int) -> None:
        self._last_edit_epoch[(str(proposal.group_id), str(proposal.action))] = epoch

    def _proposal_rejection_key(self, proposal: Any) -> tuple[str, str, int, str]:
        return (
            str(proposal.group_id),
            str(proposal.action),
            int(proposal.level),
            str(proposal.payload.get("target_group_id", "")),
        )

    def _rejection_backoff_batches(self, proposal: Any) -> int:
        key = self._proposal_rejection_key(proposal)
        streak = self._batch_rejection_streaks.get(key, 0)
        base = max(
            4,
            int(getattr(self.config.signals, "consensus_checks", 1)) * 4,
            int(getattr(self.config.automation, "proposal_limit", 1)) * 4,
        )
        return base * (2 ** min(streak, _BACKOFF_STREAK_CAP))

    def _is_rejection_backoff_active(self, proposal: Any, batch: int) -> bool:
        return batch <= self._batch_rejection_until.get(self._proposal_rejection_key(proposal), 0)

    def _mark_rejected_proposal(self, proposal: Any, batch: int, reason: str) -> int:
        key = self._proposal_rejection_key(proposal)
        self._batch_rejection_streaks[key] = self._batch_rejection_streaks.get(key, 0) + 1
        retry_after_batch = batch + self._rejection_backoff_batches(proposal)
        self._batch_rejection_until[key] = retry_after_batch
        return retry_after_batch

    def _clear_rejected_proposal(self, proposal: Any) -> None:
        key = self._proposal_rejection_key(proposal)
        self._batch_rejection_until.pop(key, None)
        self._batch_rejection_streaks.pop(key, None)

    def _finish_epoch(self, epoch: int) -> None:
        self._sentinel_add_groups_this_epoch.clear()
        self._sentinel_adds_this_epoch = 0
        self._current_epoch = epoch + 1

    # ── Shared level-density helpers ─────────────────────────────────────────

    def _compute_level_state(
        self, state: GraphState
    ) -> tuple[dict[int, int], dict[int, list[tuple[float, str, str]]]]:
        """Precompute per-level density data used by both batch and epoch passes.

        Returns (nodes_per_level, realloc_by_level).
        realloc_by_level maps level → sorted [(activity, node_id, group_id)]
        of dormant non-anchor nodes eligible for reallocation (Option A).
        Global density is folded into _is_level_growth_blocked so there is no
        separate hard-cap flag — growth resistance is a continuous function of
        both level and global density.
        """
        nodes_per_level: dict[int, int] = {}
        for g in state.groups.values():
            nodes_per_level[g.level] = nodes_per_level.get(g.level, 0) + g.size

        retire_floor = float(self.config.signals.dead_drop_threshold)
        anchor_ids: set[str] = {
            g.anchor_node_id for g in state.groups.values() if g.anchor_node_id
        }
        realloc_by_level: dict[int, list[tuple[float, str, str]]] = {}
        for g in state.groups.values():
            if g.size <= 1:
                continue
            for nid in g.node_ids:
                if nid in anchor_ids:
                    continue
                nd = state.nodes.get(nid)
                if nd is None or not nd.active:
                    continue
                activity = nd.usage_ema + nd.attention_ema
                # Skip zero-activity nodes — just added, no signal yet; retiring
                # them immediately would undo growth the moment it fires.
                if 0.0 < activity < retire_floor:
                    realloc_by_level.setdefault(g.level, []).append(
                        (activity, nid, g.group_id)
                    )
        for lvl in realloc_by_level:
            realloc_by_level[lvl].sort()

        return nodes_per_level, realloc_by_level

    def _growth_resistance(self, target_level: int, nodes_per_level: dict[int, int]) -> float:
        """Continuous growth resistance. 0 = no resistance, >1.0 = blocked."""
        level_bank = max(1, self.config.graph.node_bank_size)
        level_density = nodes_per_level.get(target_level, 0) / level_bank
        global_density = self.state.active_nodes / max(1, self.config.graph.max_nodes)
        density = max(level_density, global_density)
        # Resistance rises steeply as density approaches 1.0
        # At density=0: resistance=0. At density=grow_threshold: resistance=1.0.
        # Above grow_threshold: resistance > 1.0 (blocked).
        grow_threshold = float(getattr(self.config.adaptive, "grow_threshold", 1.0))
        if density <= 0.0:
            return 0.0
        return density / max(grow_threshold - density + 1e-6, 1e-6)

    def _is_level_growth_blocked(
        self,
        target_level: int,
        nodes_per_level: dict[int, int],
    ) -> bool:
        """Return True when density at the target level or globally meets grow_threshold.

        Both level density and global density are folded into a single continuous
        signal — no separate hard-cap flag.  grow_threshold is the zero-crossing:
        below it, growth is permitted; at or above it, growth is resisted.  The
        factor tuner adjusts grow_threshold based on observed pressure balance,
        so the effective capacity limit adapts to what the task actually needs.
        """
        return self._growth_resistance(target_level, nodes_per_level) >= 1.0

    def _attempt_reallocation(
        self,
        target_level: int,
        proposal: Any,
        state: GraphState,
        nodes_per_level: dict[int, int],
        realloc_by_level: dict[int, list[tuple[float, str, str]]],
        changed_groups: set[str],
        retired_nodes: set[str],
        events: list[dict[str, Any]],
        time_ref: int,
        time_key: str,
        current_epoch: int,
    ) -> bool:
        """Option A: retire a dormant node to free a slot, then allow growth.

        Mutates nodes_per_level and realloc_by_level in place so the caller's
        subsequent _is_level_growth_blocked check reflects the freed slot.
        Returns True if a slot was freed.
        """
        candidates = list(realloc_by_level.get(target_level, []))
        while candidates:
            _act, _dead_nid, _dead_gid = candidates.pop(0)
            if _dead_gid in changed_groups or _dead_gid == proposal.group_id:
                continue
            dead_group = state.groups.get(_dead_gid)
            if dead_group is None or dead_group.size <= 1:
                continue
            prune_p = EditProposal(
                action="prune_node",
                group_id=_dead_gid,
                level=dead_group.level,
                score=1.0,
                reason="reallocation_freeing_dormant_node",
                payload={"target_node_id": _dead_nid},
            )
            prune_result = self.model.apply_edit(prune_p)
            if prune_result is None:
                continue
            self._mark_edit_epoch(prune_p, current_epoch)
            changed_groups.add(_dead_gid)
            _retired = str(prune_result.get("retired_node_id", ""))
            if _retired:
                retired_nodes.add(_retired)
            self.state.drop_events += 1
            self.state.prune_events_epoch += 1
            self.state.reallocate_events += 1
            nodes_per_level[target_level] = max(0, nodes_per_level.get(target_level, 0) - 1)
            realloc_by_level[target_level] = candidates
            events.append(
                {
                    "time": now_iso(),
                    "type": "edit_applied",
                    time_key: time_ref,
                    "reallocation_prune": True,
                    **prune_result,
                }
            )
            return True
        return False

    def _filter_supported_proposals(
        self,
        proposals: list[Any],
        events: list[dict[str, Any]],
        time_key: str,
        time_ref: int,
    ) -> list[Any]:
        """Return only proposals the model reports it can handle.

        Proposals rejected by ``model.supports_edit`` are dropped and a
        ``edit_not_supported`` event is appended so callers have full
        visibility.  ``time_key`` / ``time_ref`` distinguish epoch vs batch
        contexts (e.g. ``"epoch"`` / ``epoch_number`` or
        ``"batch"`` / ``self._batch_counter``).
        """
        out: list[Any] = []
        for proposal in proposals:
            if hasattr(self.model, "supports_edit") and not self.model.supports_edit(proposal):
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_not_supported",
                        time_key: time_ref,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "level": proposal.level,
                        "score": proposal.score,
                    }
                )
                continue
            out.append(proposal)
        return out

    def _reset_epoch_counters(self, epoch: int) -> None:
        self.state.add_events_epoch = 0
        self.state.push_events_epoch = 0
        self.state.prune_events_epoch = 0
        self.state.pull_events_epoch = 0
        self.state.merge_events_epoch = 0
        self.state.split_events_epoch = 0
        self.state.max_net_pressure_epoch = 0.0
        self.state.mean_net_pressure_epoch = 0.0
        self._counter_epoch = epoch

    def _ensure_epoch_counters(self, epoch: int) -> None:
        if self._counter_epoch != epoch:
            self._reset_epoch_counters(epoch)

    def _record_applied_edit(self, proposal: Any) -> None:
        if proposal.action == "add_node":
            self.state.grow_events += 1
            self.state.add_events_epoch += 1
        elif proposal.action == "push_node":
            self.state.grow_events += 1
            self.state.push_events_epoch += 1
        elif proposal.action == "prune_node":
            self.state.drop_events += 1
            self.state.prune_events_epoch += 1
        elif proposal.action == "pull_node":
            self.state.drop_events += 1
            self.state.pull_events_epoch += 1
        elif proposal.action == "split_group":
            self.state.split_events += 1
            self.state.split_events_epoch += 1
        elif proposal.action == "merge_groups":
            self.state.merge_events += 1
            self.state.merge_events_epoch += 1

    def _factor_bounds(self, factor_name: str) -> tuple[float, float]:
        _, _, lower, upper, _ = _FACTOR_TARGETS[factor_name]
        if factor_name == "dead_drop_threshold":
            upper = min(upper, float(self.config.signals.dead_wake_threshold) - 0.01)
        elif factor_name == "dead_wake_threshold":
            lower = max(lower, float(self.config.signals.dead_drop_threshold) + 0.01)
        elif factor_name == "node_wake_threshold":
            upper = min(upper, float(self.config.signals.promote_threshold))
        elif factor_name == "promote_threshold":
            lower = max(lower, float(self.config.signals.node_wake_threshold))
        elif factor_name == "node_retire_threshold":
            lower = max(lower, float(self.config.signals.demote_threshold))
        elif factor_name == "demote_threshold":
            upper = min(upper, float(self.config.signals.node_retire_threshold))
        elif factor_name == "target_group_size":
            lower = max(lower, float(self.config.grouping.min_group_size))
            upper = min(upper, float(self.config.grouping.max_group_size))
        elif factor_name == "min_group_size":
            upper = min(upper, float(self.config.grouping.target_group_size))
        elif factor_name == "max_group_size":
            lower = max(lower, float(self.config.grouping.target_group_size))
        if upper < lower:
            _, _, lower, upper, _ = _FACTOR_TARGETS[factor_name]
        return lower, upper

    def _factor_adjustment_limits(
        self, factor_name: str, lower: float, upper: float
    ) -> tuple[float, float]:
        _, _, absolute_lower, absolute_upper, is_int = _FACTOR_TARGETS[factor_name]
        section_name, field_name, _, _, _ = _FACTOR_TARGETS[factor_name]
        baseline = self._factor_baselines.setdefault(
            factor_name,
            float(getattr(getattr(self.config, section_name), field_name)),
        )
        max_adjustment = max(0.0, float(self.config.factor_adaptation.max_adjustment))
        absolute_span = max(absolute_upper - absolute_lower, 1e-9)
        if is_int and max_adjustment > 0.0:
            limit = max(1.0, absolute_span * max_adjustment)
        else:
            limit = absolute_span * max_adjustment
        return max(lower, baseline - limit), min(upper, baseline + limit)

    def _adjust_factor(
        self,
        events: list[dict[str, Any]],
        epoch: int,
        factor_name: str,
        direction: float,
        reason: str,
    ) -> None:
        if factor_name not in _FACTOR_TARGETS or direction == 0.0:
            return
        adaptation = self.config.factor_adaptation
        if not adaptation.enabled:
            return
        sensitivity = float(adaptation.sensitivities.get(factor_name, 0.0))
        if sensitivity <= 0.0:
            return

        section_name, field_name, _, _, is_int = _FACTOR_TARGETS[factor_name]
        section = getattr(self.config, section_name)
        current = float(getattr(section, field_name))
        lower, upper = self._factor_bounds(factor_name)
        lower, upper = self._factor_adjustment_limits(factor_name, lower, upper)
        if upper < lower:
            return

        rate = max(0.0, float(adaptation.learning_rate))
        span = max(upper - lower, 1e-9)
        delta = direction * min(sensitivity, 1.0) * rate * span
        if delta == 0.0:
            return

        if is_int:
            residual = self._factor_residuals.get(factor_name, 0.0) + delta
            steps = int(residual)
            if steps == 0:
                self._factor_residuals[factor_name] = residual
                return
            self._factor_residuals[factor_name] = residual - steps
            proposed = current + steps
            new_value = int(round(max(lower, min(upper, proposed))))
            old_value: int | float = int(round(current))
        else:
            proposed = current + delta
            new_value = round(max(lower, min(upper, proposed)), 6)
            old_value = round(current, 6)

        if new_value == old_value:
            return
        setattr(section, field_name, new_value)
        if factor_name == "cooldown_epochs":
            self.config.adaptive.cooldown_epochs = int(new_value)

        events.append(
            {
                "time": now_iso(),
                "type": "factor_adjusted",
                "epoch": epoch,
                "factor": factor_name,
                "section": section_name,
                "field": field_name,
                "old_value": old_value,
                "new_value": new_value,
                "direction": "up" if new_value > old_value else "down",
                "reason": reason,
                "sensitivity": round(sensitivity, 6),
            }
        )

    def _regulate_factors(
        self,
        epoch: int,
        train_metrics: dict[str, float],
        val_metrics: dict[str, float],
        signals: list[GroupSignals],
    ) -> list[dict[str, Any]]:
        adaptation = self.config.factor_adaptation
        if not adaptation.enabled or not signals:
            return []
        if adaptation.learning_rate <= 0.0 or adaptation.max_adjustment <= 0.0:
            return []

        signal_count = max(len(signals), 1)
        mean_push = sum(signal.push for signal in signals) / signal_count
        mean_pull = sum(signal.pull for signal in signals) / signal_count
        mean_pressure = sum(signal.net_pressure for signal in signals) / signal_count
        abs_pressure = self.state.mean_net_pressure_epoch
        pressure_values = [signal.net_pressure for signal in signals]
        pressure_spread = max(pressure_values) - min(pressure_values)
        growth_candidates = sum(
            1
            for signal in signals
            if signal.wake_pressure > 0 or signal.promote_pressure > 0 or signal.wake_dead_pressure > 0
        )
        prune_candidates = sum(
            1 for signal in signals if signal.retire_pressure > 0 or signal.demote_pressure > 0
        )
        growth_fraction = growth_candidates / signal_count
        prune_fraction = prune_candidates / signal_count
        density = self.state.active_nodes / max(1, self.config.graph.max_nodes)
        grow_threshold = float(getattr(self.config.adaptive, "grow_threshold", 1.0))

        train_loss = float(train_metrics.get("loss", 0.0))
        val_loss = float(val_metrics.get("loss", train_loss))
        train_accuracy = float(train_metrics.get("accuracy", 0.0))
        val_accuracy = float(val_metrics.get("accuracy", train_accuracy))
        loss_gap = max(0.0, val_loss - train_loss)
        accuracy_gap = max(0.0, train_accuracy - val_accuracy)
        allowed_loss_gap = float(self.config.automation.accept_loss_increase)
        allowed_accuracy_gap = float(self.config.automation.accept_accuracy_drop)

        groups = list(self.last_state.groups.values())
        group_count = max(len(groups), 1)
        avg_group_size = sum(group.size for group in groups) / group_count
        tiny_groups = sum(
            1 for group in groups if group.size <= self.config.grouping.min_group_size
        )
        large_groups = sum(
            1 for group in groups if group.size >= self.config.grouping.max_group_size
        )
        tiny_fraction = tiny_groups / group_count
        large_fraction = large_groups / group_count
        avg_cohesion = sum(group.cohesion for group in groups) / group_count
        avg_cofire_strength = sum(group.cofire_strength for group in groups) / group_count
        avg_signal_attention = sum(
            float(signal.metadata.get("mean_attention", 0.0)) for signal in signals
        ) / signal_count
        avg_signal_cofire = sum(
            float(signal.metadata.get("mean_cofire", 0.0)) for signal in signals
        ) / signal_count

        nudges: dict[str, tuple[float, list[str]]] = {}

        def nudge(factors: tuple[str, ...], direction: float, reason: str) -> None:
            for factor in factors:
                total, reasons = nudges.get(factor, (0.0, []))
                if reason not in reasons:
                    reasons.append(reason)
                nudges[factor] = (total + direction, reasons)

        # ── Quality scores (computed before signal derivation) ────────────────
        _quality = self.state.quality_score
        _q_cons = self.state.consolidation_quality
        _q_proj = self.state.projection_quality
        _q_trend = self.state.quality_trend
        _q_trend_valid = len(self._quality_tracker._history) >= 3 if self._quality_tracker else False

        # ── Continuous signals ────────────────────────────────────────────────

        # Validation: how much gap exceeds tolerance (+ = overfitting, - = room)
        _loss_ratio = (loss_gap - allowed_loss_gap) / max(allowed_loss_gap, 0.001)
        _acc_ratio = (accuracy_gap - allowed_accuracy_gap) / max(allowed_accuracy_gap, 0.001)
        val_signal = max(-1.0, min(1.0, max(_loss_ratio, _acc_ratio)))

        # Growth: deviation from natural target fraction (+ = too much growth, - = too little)
        # Target fractions adapt to training phase via quality_score:
        # low quality (early/chaos) → higher growth target, lower prune target.
        # high quality (converging)  → lower growth target, higher prune target.
        _phase = max(0.0, min(1.0, _quality))
        _target_growth = 0.35 - 0.15 * _phase   # 0.35 early → 0.20 converged
        _frac_excess = (growth_fraction - _target_growth) / max(_target_growth, 0.01)
        _density_excess = (density - grow_threshold) / max(grow_threshold, 0.01)
        growth_signal = max(-1.0, min(1.0, max(_frac_excess, _density_excess)))

        # Prune target also adapts — more pruning expected as model converges.
        _target_prune = 0.10 + 0.15 * _phase   # 0.10 early → 0.25 converged
        _prune_excess = (prune_fraction - _target_prune) / max(_target_prune, 0.01)
        _pull_vs_push = (mean_pull - mean_push) / max(abs(mean_push) + abs(mean_pull) + 1e-6, 0.001)
        prune_signal = max(-1.0, min(1.0, 0.7 * _prune_excess + 0.3 * _pull_vs_push))

        # Quality dampening: 0 = no protection (full signal), 1 = fully protected (signals suppressed)
        # Threshold adapts with quality trend: declining → protect sooner (lower threshold),
        # improving → allow more adaptation (higher threshold).
        _trend_shift = max(-0.15, min(0.15, _q_trend * 3.0)) if _q_trend_valid else 0.0
        _q_protect_threshold = 0.65 + _trend_shift
        _quality_weight = max(0.0, _quality - _q_protect_threshold) / max(1.0 - _q_protect_threshold, 1e-6)
        if _q_trend_valid and _q_trend < 0.0:
            _quality_weight *= max(0.0, 1.0 + _q_trend * 5.0)
        _quality_weight = min(1.0, _quality_weight)
        _quality_damp = 1.0 - _quality_weight  # 1 = unprotected, 0 = protected

        # Pressure spread: volatility signal (+ = spread too wide → stabilize)
        _spread_target = max(0.35, abs_pressure * 2.0)
        spread_signal = max(-1.0, min(1.0, (pressure_spread - _spread_target) / max(_spread_target, 0.01)))

        # Group size: deviation from target (+ = too large → split, - = too small → merge)
        _target_size = float(self.config.grouping.target_group_size)
        _size_dev = (avg_group_size - _target_size) / max(_target_size, 1.0)
        _large_excess = (large_fraction - 0.25) / 0.25
        _tiny_excess = (tiny_fraction - 0.25) / 0.25
        size_signal = max(-1.0, min(1.0, 0.4 * _size_dev + 0.3 * _large_excess - 0.3 * _tiny_excess))

        # Cohesion: merge vs split direction (+ = high cohesion → merge, - = low → split)
        _cohesion_mid = (float(self.config.grouping.split_threshold) + float(self.config.grouping.merge_threshold)) / 2.0
        _cofire_weight = min(1.0, avg_cofire_strength / max(float(self.config.grouping.merge_threshold), 0.01))
        cohesion_signal = max(-1.0, min(1.0, (avg_cohesion - _cohesion_mid) / max(_cohesion_mid, 0.01)))
        merge_signal = cohesion_signal * _cofire_weight  # weighted: merge only if cofire supports it

        # Attention vs cofire dominance (+ = attention dominant, - = cofire dominant)
        attn_signal = max(-1.0, min(1.0, (avg_signal_attention - avg_signal_cofire) / 0.05))

        # Quality steering signals (+ = metric is lagging, action needed)
        _q_neutral = 0.35
        cons_signal = max(-1.0, min(1.0, (_q_neutral - _q_cons) / max(_q_neutral, 0.01)))
        proj_signal = (
            max(-1.0, min(1.0, (_q_neutral - _q_proj) / max(_q_neutral, 0.01)))
            if self.config.graph.max_levels > 1 else 0.0
        )
        trend_signal = (
            max(-1.0, min(1.0, (-_q_trend) / 0.05))
            if _q_trend_valid else 0.0
        )  # + = quality declining → stabilize

        # ── Apply proportional nudges (no if/else gates) ──────────────────────

        # Validation: tighten when overfitting, loosen when room exists
        nudge(_GROWTH_THRESHOLD_FACTORS, val_signal * _quality_damp, "validation")
        nudge(_GROWTH_SIGNAL_FACTORS, -val_signal * _quality_damp, "validation")
        nudge(_PULL_SIGNAL_FACTORS, val_signal * _quality_damp, "validation")
        nudge(_PENALTY_FACTORS, val_signal * _quality_damp, "validation")
        nudge(("accept_loss_increase", "accept_accuracy_drop"), -val_signal * _quality_damp, "validation")
        nudge(("consensus_checks", "cooldown_epochs", "ema_decay"), val_signal * _quality_damp, "validation")
        nudge(("proposal_limit", "grow_threshold", "level_fanout"), -val_signal * _quality_damp, "validation")

        # Growth pressure
        nudge(_GROWTH_THRESHOLD_FACTORS, growth_signal * _quality_damp, "growth_pressure")
        nudge(_GROWTH_SIGNAL_FACTORS, -growth_signal * _quality_damp, "growth_pressure")
        nudge(_PULL_SIGNAL_FACTORS, growth_signal * _quality_damp, "growth_pressure")
        nudge(_PENALTY_FACTORS, growth_signal * _quality_damp, "growth_pressure")
        nudge(("consensus_checks", "proposal_limit", "grow_threshold"), -growth_signal * _quality_damp, "growth_pressure")
        nudge(("pull_weight", "cooldown_epochs", "ema_decay"), growth_signal * _quality_damp, "growth_pressure")

        # Prune pressure (not quality-damped — structural, not accuracy-driven)
        nudge(_PRUNE_THRESHOLD_FACTORS, -prune_signal, "prune_pressure")
        nudge(_PULL_SIGNAL_FACTORS, -prune_signal, "prune_pressure")

        # Pressure spread → stability
        nudge(("ema_decay", "consensus_checks", "cooldown_epochs"), spread_signal, "pressure_spread")

        # Group size steering
        nudge(("split_threshold", "cofire_threshold"), size_signal, "group_size")
        nudge(("target_group_size", "min_group_size", "max_group_size"), -size_signal, "group_size")
        nudge(("tightness", "max_memberships_per_node"), -size_signal, "group_size")

        # Cohesion / cofire steering (merge vs split)
        nudge(("merge_threshold",), -merge_signal, "cohesion")
        nudge(("split_threshold",), merge_signal * 0.5, "cohesion")

        # Attention vs cofire balance
        nudge(("attention_weight", "signal_attention_weight"), attn_signal, "signal_balance")
        nudge(("cofire_weight",), -attn_signal, "signal_balance")

        # Quality-based steering
        nudge(("merge_threshold", "cofire_threshold"), -cons_signal, "consolidation_quality")
        nudge(("group_size_weight",), cons_signal, "consolidation_quality")
        nudge(("promote_threshold",), -proj_signal, "projection_quality")
        nudge(("ema_decay", "consensus_checks"), trend_signal, "quality_trend")
        nudge(("merge_threshold", "cofire_threshold"), -trend_signal * 0.5, "quality_trend")

        # Quality-protected balance: gentle nudge toward stability when quality is high and size balanced
        _size_balance_signal = -abs(avg_group_size - _target_size) / max(_target_size, 1.0)
        nudge(("group_size_weight",), _size_balance_signal * _quality_weight * 0.5, "quality_balance")

        events: list[dict[str, Any]] = []
        for factor_name, (direction, reasons) in nudges.items():
            if abs(direction) < 1e-9:
                continue
            self._adjust_factor(
                events=events,
                epoch=epoch,
                factor_name=factor_name,
                direction=direction,
                reason=",".join(reasons[:3]),
            )
        return events

    def _propose_nursery_seeds(
        self,
        state: GraphState,
        signals: list[GroupSignals],
        epoch: int,
    ) -> list[EditProposal]:
        """Bootstrap new co-activation families.

        Groups whose nodes have high novelty + usage but little co-fire history
        are tracked in a 'nursery'.  Each epoch up to nursery_budget proposals
        are generated for the most promising nursery candidates — ranked by
        novelty × usage — independently of the Tier-1/Tier-2 structural edit
        budget.  This guarantees a fledgling family can receive at least one
        growth event before it has any co-fire record to compete with.

        Lifecycle:
          Seed  → high novelty + usage detected in a low-cofire group.
          Grow  → nursery proposals fire each epoch until cofire develops.
          Graduate → cofire_strength crosses nursery_graduate_cofire;
                     the group enters normal Tier-2/Tier-1 competition.
          Expire → if cofire never develops within nursery_max_epochs, evict.
        """
        novelty_min: float = getattr(self.config.grouping, "nursery_novelty_min", 0.35)
        usage_min: float = getattr(self.config.grouping, "nursery_usage_min", 0.08)
        max_epochs: int = getattr(self.config.grouping, "nursery_max_epochs", 8)
        graduate_cofire: float = getattr(self.config.grouping, "nursery_graduate_cofire", 0.3)
        budget: int = getattr(self.config.grouping, "nursery_budget", 1)

        # Build anchor_node_id → group for this epoch (groups are rebuilt each epoch).
        anchor_to_group: dict[str, Any] = {
            g.anchor_node_id: g
            for g in state.groups.values()
            if g.anchor_node_id is not None
        }

        # ── Lifecycle: graduate or expire existing nursery entries ─────────
        to_remove: list[str] = []
        for anchor_id in self._nursery:
            group = anchor_to_group.get(anchor_id)
            if group is None:
                to_remove.append(anchor_id)  # anchor is no longer active — natural exit
            elif group.cofire_strength >= graduate_cofire:
                to_remove.append(anchor_id)  # graduated; Tier 2/1 takes over
            # No hard epoch expiry: groups age out naturally because the nursery
            # candidate score (novelty × usage) falls as a group matures, so old
            # non-developing groups are outcompeted for the budget without a cliff.
        for k in to_remove:
            del self._nursery[k]

        # ── Detection: seed new nursery candidates ─────────────────────────
        for group in state.groups.values():
            if group.anchor_node_id is None:
                continue
            if group.anchor_node_id in self._nursery:
                continue
            if group.cofire_strength >= graduate_cofire:
                continue  # already coherent — normal tiers handle it
            # Qualify by the most active + novel node in the group.
            max_novelty = max(
                (state.nodes[nid].novelty_ema for nid in group.node_ids if nid in state.nodes),
                default=0.0,
            )
            max_usage = max(
                (state.nodes[nid].usage_ema for nid in group.node_ids if nid in state.nodes),
                default=0.0,
            )
            if max_novelty >= novelty_min and max_usage >= usage_min:
                self._nursery[group.anchor_node_id] = epoch

        # ── Proposals: generate for nursery groups ranked by novelty × usage ─
        sig_by_group: dict[str, GroupSignals] = {s.group_id: s for s in signals}
        candidates: list[tuple[Any, GroupSignals, float]] = []
        for anchor_id in self._nursery:
            group = anchor_to_group.get(anchor_id)
            if group is None:
                continue
            sig = sig_by_group.get(group.group_id)
            if sig is None:
                continue
            max_nv = max(
                (state.nodes[nid].novelty_ema for nid in group.node_ids if nid in state.nodes),
                default=0.0,
            )
            max_us = max(
                (state.nodes[nid].usage_ema for nid in group.node_ids if nid in state.nodes),
                default=0.0,
            )
            candidates.append((group, sig, max_nv * max_us))

        candidates.sort(key=lambda x: x[2], reverse=True)

        proposals: list[EditProposal] = []
        for group, sig, score in candidates[:budget]:
            if sig.promote_pressure > 0 and group.anchor_node_id and group.pushed_node_id is None:
                # Promote the anchor to the next level — depth-first seeding.
                proposals.append(
                    EditProposal(
                        action="push_node",
                        group_id=group.group_id,
                        level=group.level,
                        score=score,
                        reason="nursery_family_bootstrapping",
                        payload={
                            "anchor_node_id": group.anchor_node_id,
                            "source_group_ids": [group.group_id],
                            "connectivity_mode": "previous_groups_only",
                            "level_fanout": 1,
                        },
                    )
                )
            else:
                # Add a node at the current level to grow the family's membership.
                proposals.append(
                    EditProposal(
                        action="add_node",
                        group_id=group.group_id,
                        level=group.level,
                        score=score,
                        reason="nursery_family_bootstrapping",
                        payload={"source_group_ids": [group.group_id]},
                    )
                )
        return proposals

    def end_of_epoch_events(
        self,
        epoch: int,
        train_metrics: dict[str, float],
        val_metrics: dict[str, float],
    ) -> list[dict[str, Any]]:
        """Run end-of-epoch adaptation and return a structured event log.

        Calls ``model.consume_graph_state()`` (which resets all per-batch
        accumulators) and then runs three sequential passes:

        **Pass 1 — maintenance** (no proposal-limit, no rebuild queuing):
            Review proposals (attach_dead_node, etc.) and nursery-family
            bootstrapping edits that must fire every epoch regardless of
            structural headroom.

        **Pass 2 — nursery structural** (nursery_budget):
            Grow / push / prune edits for groups in their bootstrapping
            nursery window.  Uses the same level-density guards as Pass 3
            but with a separate budget.

        **Pass 3 — structural** (proposal_limit):
            Full grow / push / prune / split / merge proposals from the edit
            engine.  Growth blocked by unified level+global density; Option A
            (dormant-node reallocation) is attempted before suppressing a
            proposal.  Suppression builds a continuous pressure that decays
            when the level opens — push_node proposals arise naturally from
            that signal via the normal promote_pressure path.

        Factor tuning (``grow_threshold``, ``node_wake_threshold``, …) runs
        at the end of every epoch based on validation-loss trend.  If any
        structural edit requires a layer rebuild, a rebuild request is queued
        via ``self.pending_rebuild_request`` for the trainer to act on.
        """
        self._current_epoch = epoch
        self.pending_rebuild_request = None
        if not hasattr(self.model, "consume_graph_state") or not hasattr(self.model, "apply_edit"):
            return [
                {
                    "time": now_iso(),
                    "type": "controller_disabled",
                    "epoch": epoch,
                    "message": "Model does not support grouped adaptive edits.",
                }
            ]

        self._ensure_epoch_counters(epoch)

        state = self.model.consume_graph_state()
        self.last_state = state
        self._update_state_summary(state)
        # Per-level group and node counts for the snapshot event.
        _snap_level_groups: dict[int, int] = {}
        _snap_level_nodes: dict[int, int] = {}
        for _g in state.groups.values():
            _snap_level_groups[_g.level] = _snap_level_groups.get(_g.level, 0) + 1
            _snap_level_nodes[_g.level] = _snap_level_nodes.get(_g.level, 0) + _g.size
        events: list[dict[str, Any]] = [
            {
                "time": now_iso(),
                "type": "graph_state_snapshot",
                "epoch": epoch,
                "active_nodes": self.state.active_nodes,
                "active_groups": self.state.active_groups,
                "active_levels": self.state.active_levels,
                # Per-level breakdown — groups and nodes at each level so the
                # gauge system can track convergence at each scale independently.
                "groups_per_level": _snap_level_groups,
                "nodes_per_level": _snap_level_nodes,
            }
        ]

        raw_signals = self.bundle.signals.compute_signals(
            state,
            self.config.signals,
            self.config.growth_penalty,
        )
        # Apply EMA smoothing and consensus gating.  Logs use the EMA-smoothed
        # net_pressure so the event trace reflects what the controller acts on.
        signals = self._apply_epoch_signals(raw_signals)
        # Compute epoch-level pressure statistics from the EMA-smoothed signals.
        if signals:
            abs_pressures = [abs(s.net_pressure) for s in signals]
            self.state.max_net_pressure_epoch = max(abs_pressures)
            self.state.mean_net_pressure_epoch = sum(abs_pressures) / len(abs_pressures)
        for signal in signals:
            # Track lifetime max pressure and the closest-to-firing pressure for diagnostics.
            self.state.max_net_pressure = max(self.state.max_net_pressure, abs(signal.net_pressure))
            best_pressure = max(
                signal.wake_pressure, signal.promote_pressure,
                signal.retire_pressure, signal.demote_pressure,
            )
            self.state.min_gap_to_fire = min(self.state.min_gap_to_fire, -best_pressure)
            events.append(
                {
                    "time": now_iso(),
                    "type": "group_signal",
                    "epoch": epoch,
                    "group_id": signal.group_id,
                    "level": signal.level,
                    "usage": signal.usage,
                    "push": signal.push,
                    "pull": signal.pull,
                    "growth_penalty": signal.growth_penalty,
                    "net_pressure": signal.net_pressure,
                    # Continuous pressure scores — positive means the action is active.
                    "wake_pressure": round(signal.wake_pressure, 4),
                    "promote_pressure": round(signal.promote_pressure, 4),
                    "retire_pressure": round(signal.retire_pressure, 4),
                    "demote_pressure": round(signal.demote_pressure, 4),
                    "closest_action": (
                        "promote" if signal.promote_pressure >= max(
                            signal.wake_pressure, signal.retire_pressure, signal.demote_pressure
                        ) and signal.promote_pressure > 0
                        else "wake" if signal.wake_pressure >= max(
                            signal.retire_pressure, signal.demote_pressure
                        ) and signal.wake_pressure > 0
                        else "retire" if signal.retire_pressure >= signal.demote_pressure
                        and signal.retire_pressure > 0
                        else "demote" if signal.demote_pressure > 0
                        else "none"
                    ),
                }
            )

        # ── Growth quality: smooth line vs chaos line triangulation ──────────
        # Compute per-level group breakdown from the current snapshot.
        _max_active_level = max((g.level for g in state.groups.values()), default=0)
        _final_level_groups = sum(1 for g in state.groups.values() if g.level == _max_active_level)
        _total_groups = len(state.groups)
        _has_multi_levels = self.config.graph.max_levels > 1

        # Lazy initialisation: use initial_active_nodes as the true pre-training
        # starting group count (each node begins as its own group), not the
        # epoch-1 post-training count which may already reflect some merges.
        if self._quality_tracker is None:
            self._quality_tracker = GrowthQualityTracker(
                num_categories=_num_categories_from_config(self.config),
                initial_total_groups=max(1, self.config.graph.initial_active_nodes),
                total_epochs=self.config.train.epochs,
                has_multiple_levels=_has_multi_levels,
            )

        _quality, _q_cons, _q_proj = self._quality_tracker.compute_quality(
            epoch, _total_groups, _final_level_groups
        )
        _q_trend = self._quality_tracker.quality_trend()
        self.state.quality_score = _quality
        self.state.consolidation_quality = _q_cons
        self.state.projection_quality = _q_proj
        self.state.quality_trend = _q_trend

        events.append(
            {
                "time": now_iso(),
                "type": "quality_snapshot",
                "epoch": epoch,
                "quality_score": round(_quality, 4),
                "consolidation_quality": round(_q_cons, 4),
                "projection_quality": round(_q_proj, 4),
                "quality_trend": round(_q_trend, 4),
                "total_groups": _total_groups,
                "final_level": _max_active_level,
                "final_level_groups": _final_level_groups,
                "smooth_total_groups": round(self._quality_tracker.smooth_total_groups(epoch), 2),
                "smooth_final_level_groups": round(
                    self._quality_tracker.smooth_final_level_groups(epoch), 2
                ),
                "num_categories": self._quality_tracker.num_categories,
                "quality_criticality": self._quality_tracker.quality_criticality(),
                # Per-level group counts mirrored here so the trainer can read
                # both quality and structure from a single event.
                "groups_per_level": {str(k): v for k, v in _snap_level_groups.items()},
            }
        )

        events.extend(self._regulate_factors(epoch, train_metrics, val_metrics, signals))

        # Final-pass review and edit proposals on the fully accumulated epoch statistics.
        # No interval gates — the proposal thresholds (cofire, cohesion, signal pressure)
        # are the only gate needed now that batch-level adaptation runs continuously.
        review_proposals = self.bundle.grouping.review_groups(state, self.config.grouping)
        edit_proposals = self.bundle.edits.propose_edits(
            state,
            signals,
            self.config.grouping,
            self.config.automation,
            graph_config=self.config.graph,
        )
        nursery_proposals = self._propose_nursery_seeds(state, signals, epoch)
        context = ControllerContext(
            epoch=epoch,
            train_loss=train_metrics["loss"],
            val_loss=val_metrics["loss"],
            train_accuracy=train_metrics["accuracy"],
            val_accuracy=val_metrics["accuracy"],
            accept_loss_increase=self.config.automation.accept_loss_increase,
            accept_accuracy_drop=self.config.automation.accept_accuracy_drop,
        )

        def _fs(proposals: list[Any]) -> list[Any]:
            return self._filter_supported_proposals(proposals, events, "epoch", epoch)

        # Maintenance proposals (e.g. attach_dead_node) are processed without a
        # proposal-limit so they never crowd out structural edit proposals.
        supported_review = _fs(review_proposals)
        # Nursery proposals — new family bootstrapping (own budget, not proposal_limit).
        supported_nursery = _fs(nursery_proposals)
        # Structural edit proposals are gated by proposal_limit.
        supported_edits = _fs(edit_proposals)

        # Pass 1: maintenance proposals (no proposal-limit, no rebuild queuing)
        changed_groups: set[str] = set()
        retired_nodes: set[str] = set()
        for proposal in supported_review:
            proposal_groups = self._proposal_groups(proposal)
            if proposal_groups & changed_groups:
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_skipped_stale_snapshot",
                        "epoch": epoch,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "reason": "proposal_touched_group_changed_by_prior_edit",
                    }
                )
                continue
            touches_retired_node = False
            for group_id in proposal_groups:
                group = state.groups.get(group_id)
                if group is not None and any(
                    node_id in retired_nodes for node_id in group.node_ids
                ):
                    touches_retired_node = True
                    break
            if touches_retired_node:
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_skipped_stale_snapshot",
                        "epoch": epoch,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "reason": "proposal_touched_node_retired_by_prior_edit",
                    }
                )
                continue
            _cd = self._cooldown_factor(proposal, epoch)
            if _cd >= 1.0:
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_suppressed",
                        "epoch": epoch,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "reason": "edit_cooldown_active",
                        "cooldown_factor": round(_cd, 4),
                    }
                )
                continue
            decision = self.bundle.validation.validate(proposal, context)
            events.append(
                {
                    "time": now_iso(),
                    "type": "edit_reviewed",
                    "epoch": epoch,
                    "action": proposal.action,
                    "group_id": proposal.group_id,
                    "level": proposal.level,
                    "score": proposal.score,
                    "accepted": decision.accepted,
                    "validation_score": round(decision.validation_score, 4),
                    "validation_reason": decision.reason,
                    "cooldown_factor": round(_cd, 4),
                }
            )
            if not decision.accepted:
                continue
            edit_result = self.model.apply_edit(proposal)
            if edit_result is None:
                continue
            self._mark_edit_epoch(proposal, epoch)
            changed_groups.update(proposal_groups)
            retired_node_id = str(edit_result.get("retired_node_id", ""))
            if retired_node_id:
                retired_nodes.add(retired_node_id)
            self._record_applied_edit(proposal)
            events.append(
                {
                    "time": now_iso(),
                    "type": "edit_applied",
                    "epoch": epoch,
                    **edit_result,
                }
            )

        # Pass 1.5: nursery proposals — new family bootstrapping.
        # These get their own budget (nursery_budget) and are processed before
        # structural edits so they are never crowded out by established groups.
        # All the same guards apply (stale snapshot, cooldown, grow_threshold,
        # validation) so nursery growth is never reckless.
        grow_threshold = float(getattr(self.config.adaptive, "grow_threshold", 1.0))
        growth_actions = {"add_node", "push_node"}

        # ── Per-level density gating ──────────────────────────────────────────
        # Compute how many active nodes exist at each level using group sizes.
        # This replaces the old single global density check (active / max_nodes)
        # which blocked ALL growth the moment level 0 filled up — even push_node
        # proposals trying to open an empty level 1.  Now each proposal is gated
        # against the unified density of its target level, which folds in the
        # global density so there is no separate hard-cap flag.
        _nodes_per_level, _realloc_by_level = self._compute_level_state(state)

        _nursery_budget: int = getattr(self.config.grouping, "nursery_budget", 1)
        for proposal in supported_nursery[:_nursery_budget]:
            proposal_groups = self._proposal_groups(proposal)
            if proposal_groups & changed_groups:
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_skipped_stale_snapshot",
                        "epoch": epoch,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "reason": "nursery_proposal_touched_changed_group",
                    }
                )
                continue
            _cd = self._cooldown_factor(proposal, epoch)
            if _cd >= 1.0:
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_suppressed",
                        "epoch": epoch,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "reason": "nursery_edit_cooldown_active",
                        "cooldown_factor": round(_cd, 4),
                    }
                )
                continue
            if proposal.action in growth_actions:
                _tgt = proposal.level + 1 if proposal.action == "push_node" else proposal.level
                if self._is_level_growth_blocked(_tgt, _nodes_per_level):
                    events.append(
                        {
                            "time": now_iso(),
                            "type": "edit_suppressed",
                            "epoch": epoch,
                            "action": proposal.action,
                            "group_id": proposal.group_id,
                            "reason": "nursery_growth_blocked_by_capacity",
                            "level": _tgt,
                            "level_nodes": _nodes_per_level.get(_tgt, 0),
                            "grow_threshold": grow_threshold,
                        }
                    )
                    continue
            decision = self.bundle.validation.validate(proposal, context)
            events.append(
                {
                    "time": now_iso(),
                    "type": "edit_reviewed",
                    "epoch": epoch,
                    "action": proposal.action,
                    "group_id": proposal.group_id,
                    "level": proposal.level,
                    "score": proposal.score,
                    "accepted": decision.accepted,
                    "validation_score": round(decision.validation_score, 4),
                    "validation_reason": decision.reason,
                    "cooldown_factor": round(_cd, 4),
                    "nursery": True,
                }
            )
            if not decision.accepted:
                continue
            edit_result = self.model.apply_edit(proposal)
            if edit_result is None:
                continue
            self._mark_edit_epoch(proposal, epoch)
            changed_groups.update(proposal_groups)
            self._record_applied_edit(proposal)
            # Keep level density current so Pass 2 density checks are accurate.
            if proposal.action == "add_node":
                _nodes_per_level[proposal.level] = _nodes_per_level.get(proposal.level, 0) + 1
            elif proposal.action == "push_node":
                _nodes_per_level[proposal.level + 1] = _nodes_per_level.get(proposal.level + 1, 0) + 1
            elif proposal.action in ("prune_node", "pull_node"):
                _lvl = edit_result.get("level", proposal.level)
                _nodes_per_level[_lvl] = max(0, _nodes_per_level.get(_lvl, 0) - 1)
            events.append(
                {
                    "time": now_iso(),
                    "type": "edit_applied",
                    "epoch": epoch,
                    "nursery": True,
                    **edit_result,
                }
            )

        # Pass 2: structural edit proposals (gated by proposal_limit; may queue a rebuild)
        for proposal in supported_edits[: self.config.automation.proposal_limit]:
            proposal_groups = self._proposal_groups(proposal)
            if proposal_groups & changed_groups:
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_skipped_stale_snapshot",
                        "epoch": epoch,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "reason": "proposal_touched_group_changed_by_prior_edit",
                    }
                )
                continue
            _cd = self._cooldown_factor(proposal, epoch)
            if _cd >= 1.0:
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_suppressed",
                        "epoch": epoch,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "reason": "edit_cooldown_active",
                        "cooldown_factor": round(_cd, 4),
                    }
                )
                continue
            if proposal.action in growth_actions:
                # Determine target level: push_node targets level+1, add_node stays at level.
                _target_lvl = proposal.level + 1 if proposal.action == "push_node" else proposal.level
                if self._is_level_growth_blocked(_target_lvl, _nodes_per_level):
                    self.state.growth_suppressed_count += 1
                    # Update suppression pressure (EMA toward 1.0 each blocked epoch).
                    _sp = self._suppression_pressure.get(proposal.group_id, 0.0)
                    self._suppression_pressure[proposal.group_id] = 0.7 * _sp + 0.3

                    # ── Option A: Grow-via-swap ────────────────────────────────
                    # Retire a dormant node to free a slot, then allow growth.
                    if not self._attempt_reallocation(
                        _target_lvl,
                        proposal,
                        state,
                        _nodes_per_level,
                        _realloc_by_level,
                        changed_groups,
                        retired_nodes,
                        events,
                        epoch,
                        "epoch",
                        epoch,
                    ):
                        # Truly blocked — no swap candidate available.
                        events.append(
                            {
                                "time": now_iso(),
                                "type": "growth_suppressed",
                                "epoch": epoch,
                                "action": proposal.action,
                                "group_id": proposal.group_id,
                                "reason": "grow_threshold_reached",
                                "level": _target_lvl,
                                "level_nodes": _nodes_per_level.get(_target_lvl, 0),
                                "growth_resistance": round(
                                    self._growth_resistance(_target_lvl, _nodes_per_level), 4
                                ),
                                "suppression_pressure": round(
                                    self._suppression_pressure.get(proposal.group_id, 0.0), 4
                                ),
                            }
                        )
                        continue
                    # Swap succeeded — fall through to process the original growth proposal.
                else:
                    # Unblocked — decay suppression pressure back toward 0.
                    _sp = self._suppression_pressure.get(proposal.group_id, 0.0)
                    if _sp > 0.0:
                        self._suppression_pressure[proposal.group_id] = 0.7 * _sp
            decision = self.bundle.validation.validate(proposal, context)
            events.append(
                {
                    "time": now_iso(),
                    "type": "edit_reviewed",
                    "epoch": epoch,
                    "action": proposal.action,
                    "group_id": proposal.group_id,
                    "level": proposal.level,
                    "score": proposal.score,
                    "accepted": decision.accepted,
                    "validation_score": round(decision.validation_score, 4),
                    "validation_reason": decision.reason,
                    "cooldown_factor": round(_cd, 4),
                }
            )
            if not decision.accepted:
                continue
            if hasattr(
                self.model, "requires_external_rebuild"
            ) and self.model.requires_external_rebuild(proposal):
                rebuild_plan = (
                    self.model.plan_external_rebuild(proposal)
                    if hasattr(self.model, "plan_external_rebuild")
                    else {}
                )
                self.pending_rebuild_request = {
                    "proposal": proposal,
                    "plan": rebuild_plan,
                }
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_queued_for_rebuild",
                        "epoch": epoch,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "level": proposal.level,
                        "score": proposal.score,
                        "rebuild_plan": rebuild_plan,
                    }
                )
                break
            edit_result = self.model.apply_edit(proposal)
            if edit_result is None:
                continue
            self._mark_edit_epoch(proposal, epoch)
            changed_groups.update(proposal_groups)
            self._record_applied_edit(proposal)
            # Keep level density current for the remainder of this pass.
            if proposal.action == "add_node":
                _nodes_per_level[proposal.level] = _nodes_per_level.get(proposal.level, 0) + 1
            elif proposal.action == "push_node":
                _nodes_per_level[proposal.level + 1] = _nodes_per_level.get(proposal.level + 1, 0) + 1
            elif proposal.action in ("prune_node", "pull_node"):
                _lvl = edit_result.get("level", proposal.level)
                _nodes_per_level[_lvl] = max(0, _nodes_per_level.get(_lvl, 0) - 1)
            events.append(
                {
                    "time": now_iso(),
                    "type": "edit_applied",
                    "epoch": epoch,
                    **edit_result,
                }
            )

        self._finish_epoch(epoch)
        return events

    def consume_rebuild_request(self) -> dict[str, Any] | None:
        request = self.pending_rebuild_request
        self.pending_rebuild_request = None
        return request

    def end_of_batch_events(
        self,
        train_metrics: dict[str, float],
        val_metrics: dict[str, float],
    ) -> list[dict[str, Any]]:
        """Adapt after every training batch.

        Rebuilds graph state from accumulated statistics on every batch
        (non-destructive peek — accumulators keep building until
        consume_graph_state() at epoch end resets them).

        Runs group review (merge/split), nursery seeds, and structural edit
        proposals (grow/prune) on every batch so the network is continuously
        fluid rather than reforming in epoch chunks.  All changes that can be
        represented by mask are applied immediately.  An external rebuild
        (growing the node bank or adding a level) is only queued when
        _spare_capacity hits zero — everything else stays in-place.
        """
        if not hasattr(self.model, "_build_graph_state") or not hasattr(self.model, "apply_edit"):
            return []

        self._batch_counter += 1
        current_epoch = self._current_epoch
        self._ensure_epoch_counters(current_epoch)

        # Always build a fresh view from accumulated stats — no reset, no caching.
        state = self.model._build_graph_state()
        self.last_state = state
        self._update_state_summary(state)

        raw_signals = self.bundle.signals.compute_signals(
            state,
            self.config.signals,
            self.config.growth_penalty,
        )
        signals = self._compute_batch_signals(raw_signals)
        if signals:
            abs_pressures = [abs(signal.net_pressure) for signal in signals]
            self.state.max_net_pressure_epoch = max(
                self.state.max_net_pressure_epoch,
                max(abs_pressures),
            )
            self.state.mean_net_pressure_epoch = sum(abs_pressures) / len(abs_pressures)
        for signal in signals:
            self.state.max_net_pressure = max(
                self.state.max_net_pressure, abs(signal.net_pressure)
            )
            best_gap = max(
                signal.net_pressure - self.config.signals.node_wake_threshold,
                signal.net_pressure - self.config.signals.promote_threshold,
                self.config.signals.node_retire_threshold - signal.net_pressure,
                self.config.signals.demote_threshold - signal.net_pressure,
            )
            self.state.min_gap_to_fire = min(self.state.min_gap_to_fire, -best_gap)

        # All three proposal sources — every batch, not epoch-gated.
        review_proposals = self.bundle.grouping.review_groups(state, self.config.grouping)
        nursery_proposals = self._propose_nursery_seeds(state, signals, current_epoch)
        edit_proposals = self.bundle.edits.propose_edits(
            state,
            signals,
            self.config.grouping,
            self.config.automation,
            graph_config=self.config.graph,
        )

        context = ControllerContext(
            epoch=current_epoch,
            train_loss=train_metrics["loss"],
            val_loss=val_metrics["loss"],
            train_accuracy=train_metrics["accuracy"],
            val_accuracy=val_metrics["accuracy"],
            accept_loss_increase=self.config.automation.accept_loss_increase,
            accept_accuracy_drop=self.config.automation.accept_accuracy_drop,
        )
        events: list[dict[str, Any]] = []

        def _fs(proposals: list[Any]) -> list[Any]:
            return self._filter_supported_proposals(
                proposals, events, "batch", self._batch_counter
            )

        growth_actions = {"add_node", "push_node"}
        _nodes_per_level, _realloc_by_level = self._compute_level_state(state)
        _grow_threshold = float(getattr(self.config.adaptive, "grow_threshold", 1.0))

        sentinel_add_budget = max(1, int(self.config.automation.proposal_limit))
        changed_groups: set[str] = set()
        retired_nodes: set[str] = set()

        def _apply_proposal(proposal: Any, limit_growth: bool) -> bool:
            """Try to apply one proposal.  Returns True if a rebuild was queued
            (caller should break) or False to continue the loop."""
            nonlocal changed_groups, retired_nodes
            proposal_groups = self._proposal_groups(proposal)
            if proposal_groups & changed_groups:
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_skipped_stale_snapshot",
                        "batch": self._batch_counter,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "reason": "proposal_touched_group_changed_by_prior_edit",
                    }
                )
                return False
            touches_retired_node = False
            for group_id in proposal_groups:
                group = state.groups.get(group_id)
                if group is not None and any(
                    node_id in retired_nodes for node_id in group.node_ids
                ):
                    touches_retired_node = True
                    break
            if touches_retired_node:
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_skipped_stale_snapshot",
                        "batch": self._batch_counter,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "reason": "proposal_touched_node_retired_by_prior_edit",
                    }
                )
                return False
            if limit_growth and proposal.action in growth_actions:
                _btgt = proposal.level + 1 if proposal.action == "push_node" else proposal.level
                if self._is_level_growth_blocked(_btgt, _nodes_per_level):
                    # Option A: retire a dormant node to free a slot, then allow growth.
                    if not self._attempt_reallocation(
                        _btgt,
                        proposal,
                        state,
                        _nodes_per_level,
                        _realloc_by_level,
                        changed_groups,
                        retired_nodes,
                        events,
                        self._batch_counter,
                        "batch",
                        current_epoch,
                    ):
                        self.state.growth_suppressed_count += 1
                        # Use same backoff as edit_rejected to avoid flooding the
                        # log with thousands of suppression events per epoch.
                        if not self._is_rejection_backoff_active(proposal, self._batch_counter):
                            next_log = self._mark_rejected_proposal(
                                proposal, self._batch_counter, "grow_threshold_reached"
                            )
                            events.append(
                                {
                                    "time": now_iso(),
                                    "type": "growth_suppressed",
                                    "batch": self._batch_counter,
                                    "action": proposal.action,
                                    "group_id": proposal.group_id,
                                    "reason": "grow_threshold_reached",
                                    "level": _btgt,
                                    "growth_resistance": round(
                                        self._growth_resistance(_btgt, _nodes_per_level), 4
                                    ),
                                    "next_log_after_batch": next_log,
                                }
                            )
                        return False
                    # Swap succeeded — fall through to process the proposal.
            if proposal.action == "add_node":
                if proposal.group_id in self._sentinel_add_groups_this_epoch:
                    return False
                if self._sentinel_adds_this_epoch >= sentinel_add_budget:
                    return False
            if self._cooldown_factor(proposal, current_epoch) >= 1.0:
                return False
            decision = self.bundle.validation.validate(proposal, context)
            if not decision.accepted:
                if not self._is_rejection_backoff_active(proposal, self._batch_counter):
                    next_log_after_batch = self._mark_rejected_proposal(
                        proposal,
                        self._batch_counter,
                        decision.reason,
                    )
                    events.append(
                        {
                            "time": now_iso(),
                            "type": "edit_rejected",
                            "batch": self._batch_counter,
                            "action": proposal.action,
                            "group_id": proposal.group_id,
                            "level": proposal.level,
                            "score": proposal.score,
                            "validation_reason": decision.reason,
                            "next_log_after_batch": next_log_after_batch,
                        }
                    )
                return False
            if hasattr(
                self.model, "requires_external_rebuild"
            ) and self.model.requires_external_rebuild(proposal):
                rebuild_plan = (
                    self.model.plan_external_rebuild(proposal)
                    if hasattr(self.model, "plan_external_rebuild")
                    else {}
                )
                self.pending_rebuild_request = {
                    "proposal": proposal,
                    "plan": rebuild_plan,
                    "batch": self._batch_counter,
                    "epoch": current_epoch,
                }
                self._clear_rejected_proposal(proposal)
                events.append(
                    {
                        "time": now_iso(),
                        "type": "edit_queued_for_rebuild",
                        "batch": self._batch_counter,
                        "epoch": current_epoch,
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "level": proposal.level,
                        "score": proposal.score,
                        "rebuild_plan": rebuild_plan,
                    }
                )
                return True  # caller must break — rebuild pending
            edit_result = self.model.apply_edit(proposal)
            if edit_result is None:
                return False
            self._clear_rejected_proposal(proposal)
            self._mark_edit_epoch(proposal, current_epoch)
            changed_groups.update(proposal_groups)
            retired_node_id = str(edit_result.get("retired_node_id", ""))
            if retired_node_id:
                retired_nodes.add(retired_node_id)
            self._record_applied_edit(proposal)
            if proposal.action == "add_node":
                self._sentinel_add_groups_this_epoch.add(str(proposal.group_id))
                self._sentinel_adds_this_epoch += 1
                # Keep level density current within this batch so subsequent
                # proposals don't see stale headroom.
                _nodes_per_level[proposal.level] = _nodes_per_level.get(proposal.level, 0) + 1
            elif proposal.action == "push_node":
                _tgt = proposal.level + 1
                _nodes_per_level[_tgt] = _nodes_per_level.get(_tgt, 0) + 1
            elif proposal.action in ("prune_node", "pull_node"):
                _lvl = edit_result.get("level", proposal.level)
                _nodes_per_level[_lvl] = max(0, _nodes_per_level.get(_lvl, 0) - 1)
            events.append(
                {
                    "time": now_iso(),
                    "type": "edit_applied",
                    "batch": self._batch_counter,
                    **edit_result,
                }
            )
            return False

        # Pass 1: maintenance — merge/split review and nursery, no proposal_limit.
        rebuild_queued = False
        for proposal in _fs(review_proposals + nursery_proposals):
            if _apply_proposal(proposal, limit_growth=False):
                rebuild_queued = True
                break

        # Pass 2: structural edits (grow/prune), gated by proposal_limit.
        if not rebuild_queued:
            for proposal in _fs(edit_proposals)[: self.config.automation.proposal_limit]:
                if _apply_proposal(proposal, limit_growth=True):
                    break

        return events

    def summary(self) -> dict[str, Any]:
        qt = self._quality_tracker
        return {
            "grow_events": self.state.grow_events,
            "drop_events": self.state.drop_events,
            "split_events": self.state.split_events,
            "merge_events": self.state.merge_events,
            "active_nodes": self.state.active_nodes,
            "active_groups": self.state.active_groups,
            "active_levels": self.state.active_levels,
            "max_net_pressure": round(self.state.max_net_pressure, 4),
            "growth_suppressed_count": self.state.growth_suppressed_count,
            "reallocate_events": self.state.reallocate_events,
            "min_gap_to_fire": (
                round(self.state.min_gap_to_fire, 4)
                if self.state.min_gap_to_fire != float("inf")
                else None
            ),
            # Growth quality — where the trial's trajectory sat between chaos and perfect.
            "quality_score": round(self.state.quality_score, 4),
            "consolidation_quality": round(self.state.consolidation_quality, 4),
            "projection_quality": round(self.state.projection_quality, 4),
            "quality_trend": round(self.state.quality_trend, 4),
            "num_categories": qt.num_categories if qt is not None else None,
        }


def build_adaptive_controller(
    config: ExperimentConfig, model: nn.Module
) -> StaticAdaptiveController | GroupGraphAdaptiveController:
    if (
        config.adaptive.enabled
        and config.graph.enabled
        and hasattr(model, "consume_graph_state")
        and hasattr(model, "apply_edit")
    ):
        return GroupGraphAdaptiveController(config, model)
    return StaticAdaptiveController(config, model)
