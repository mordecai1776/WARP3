from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from adaptive_layers.config import (
    AutomationConfig,
    GraphConfig,
    GroupingConfig,
    GrowthPenaltyConfig,
    SignalConfig,
)
from adaptive_layers.group_graph import (
    EditProposal,
    GraphState,
    GroupSignals,
    ValidationDecision,
    compute_growth_penalty,
    compute_net_pressure,
    select_anchor_node,
    summarize_group,
)


@dataclass(slots=True)
class ControllerContext:
    epoch: int
    train_loss: float
    val_loss: float
    train_accuracy: float
    val_accuracy: float
    # Thresholds passed from AutomationConfig so the validator can use them.
    accept_loss_increase: float = 0.01
    accept_accuracy_drop: float = 0.002


class GroupingPolicy(Protocol):
    name: str

    def review_groups(self, state: GraphState, config: GroupingConfig) -> list[EditProposal]: ...


class SignalPolicy(Protocol):
    name: str

    def compute_signals(
        self,
        state: GraphState,
        signal_config: SignalConfig,
        growth_config: GrowthPenaltyConfig,
    ) -> list[GroupSignals]: ...


class EditPolicy(Protocol):
    name: str

    def propose_edits(
        self,
        state: GraphState,
        signals: list[GroupSignals],
        grouping_config: GroupingConfig,
        automation_config: AutomationConfig,
        graph_config: GraphConfig | None = None,
    ) -> list[EditProposal]: ...


class ValidationPolicy(Protocol):
    name: str

    def validate(
        self, proposal: EditProposal, context: ControllerContext
    ) -> ValidationDecision: ...


@dataclass(slots=True)
class AutomationBundle:
    grouping: GroupingPolicy
    signals: SignalPolicy
    edits: EditPolicy
    validation: ValidationPolicy


class CofireOverlapReview:
    name = "cofire_overlap"

    def review_groups(self, state: GraphState, config: GroupingConfig) -> list[EditProposal]:
        proposals: list[EditProposal] = []

        # ── merge: two overlapping groups that both fire strongly together ────
        # merge_pressure for each group = cofire_strength − merge_threshold.
        # The two pressures are averaged into a single combined score — no hard
        # gate on either individually.  A group with slightly sub-threshold
        # cofire can still participate if its neighbour's pressure is strong
        # enough to push the combined score above zero.  The combined score is
        # the single test: positive → propose, zero-or-negative → skip.
        already_proposed_merge: set[frozenset[str]] = set()
        groups_used_for_merge: set[str] = set()
        for group in state.groups.values():
            if group.group_id in groups_used_for_merge:
                continue
            merge_pressure_group = group.cofire_strength - float(config.merge_threshold)
            for neighbour_id in group.overlap_group_ids:
                if neighbour_id in groups_used_for_merge:
                    continue
                pair_key = frozenset({group.group_id, neighbour_id})
                if pair_key in already_proposed_merge:
                    continue
                neighbour = state.groups.get(neighbour_id)
                if neighbour is None or neighbour.level != group.level:
                    continue
                merge_pressure_neighbour = neighbour.cofire_strength - float(config.merge_threshold)
                # Combined score: weighted average of both pressures.
                # Positive only when the pair collectively exceeds the threshold.
                merge_score = (merge_pressure_group + merge_pressure_neighbour) / 2.0
                if merge_score <= 0.0:
                    continue
                # Keep the larger group; dissolve the smaller one.
                primary = group if group.size >= neighbour.size else neighbour
                secondary = neighbour if primary is group else group
                proposals.append(
                    EditProposal(
                        action="merge_groups",
                        group_id=primary.group_id,
                        level=primary.level,
                        score=merge_score,
                        reason="high_cofire_overlap_suggests_redundant_groups",
                        payload={"target_group_id": secondary.group_id},
                    )
                )
                already_proposed_merge.add(pair_key)
                groups_used_for_merge.update({primary.group_id, secondary.group_id})
                break

        # ── split: large group with low cohesion ──────────────────────────────
        # split_pressure: how much cohesion falls below split_threshold
        # (- means cohesion is high/OK, + means cohesion is low → split needed)
        # size_factor: continuous weight rising from 0 at min_group_size to 1 at
        # 2×min_group_size.  Replaces the hard `size < 2 × min` gate — split score
        # approaches zero smoothly as size shrinks, so there is no hard cliff, but
        # a group at exactly min_group_size cannot score above zero.
        for group in state.groups.values():
            split_pressure = float(config.split_threshold) - group.cohesion
            if split_pressure <= 0.0:
                continue
            _min = max(float(config.min_group_size), 1.0)
            size_factor = min(1.0, max(0.0, (group.size - _min) / _min))
            split_score = split_pressure * size_factor
            if split_score <= 0.0:
                continue
            proposals.append(
                EditProposal(
                    action="split_group",
                    group_id=group.group_id,
                    level=group.level,
                    score=split_score,
                    reason="low_cohesion_large_group_should_split",
                )
            )

        return proposals


class WeightedPushPullSignals:
    name = "weighted_push_pull"

    def compute_signals(
        self,
        state: GraphState,
        signal_config: SignalConfig,
        growth_config: GrowthPenaltyConfig,
    ) -> list[GroupSignals]:
        signals: list[GroupSignals] = []
        group_count = len(state.groups)
        node_count = state.total_nodes()

        # Pre-compute average group size per level for normalisation.
        level_group_sizes: dict[int, list[int]] = {}
        for group in state.groups.values():
            level_group_sizes.setdefault(group.level, []).append(group.size)
        level_avg_size: dict[int, float] = {
            level: sum(sizes) / max(len(sizes), 1) for level, sizes in level_group_sizes.items()
        }

        # Per-level node and group counts for local penalty terms
        level_node_counts: dict[int, int] = {}
        level_group_counts: dict[int, int] = {}
        for _g in state.groups.values():
            level_node_counts[_g.level] = level_node_counts.get(_g.level, 0) + _g.size
            level_group_counts[_g.level] = level_group_counts.get(_g.level, 0) + 1

        for group in state.groups.values():
            summary = summarize_group(group, state.nodes)

            # Group-size ratio vs the average for this level.
            # > 1.0 means the group is larger than average → extra push.
            # < 1.0 means the group is smaller than average → extra pull.
            avg_size = level_avg_size.get(group.level, max(summary["size"], 1.0))
            size_ratio = summary["size"] / max(avg_size, 1.0)
            size_push_bonus = signal_config.group_size_weight * max(0.0, 1.0 - size_ratio)  # small → grow
            size_pull_bonus = signal_config.group_size_weight * max(0.0, size_ratio - 1.0)  # large → shrink

            push = signal_config.push_weight * (
                signal_config.usage_weight * summary["mean_usage"]
                + signal_config.dead_usage_weight * summary["mean_dead_usage"]
                + signal_config.attention_weight * max(summary["mean_attention"], 0.0)
                + signal_config.saturation_weight * max(summary["mean_saturation"], 0.0)
                + signal_config.novelty_weight * max(summary["mean_novelty"], 0.0)
                + signal_config.cofire_weight * max(summary["mean_cofire"], 0.0)
                + getattr(signal_config, "class_coherence_weight", 0.0)
                  * max(summary.get("class_coherence", 0.0), 0.0)
                + size_push_bonus
            )
            # Overlap fraction: normalise raw overlap count by level-local group count so this
            # term stays in [0, 1] like every other pull component.
            _level_grp_count = level_group_counts.get(group.level, 1)
            overlap_fraction = summary["overlap_count"] / max(1.0, float(_level_grp_count))
            _idle_min_size = max(1, getattr(signal_config, "idle_pull_min_group_size", 1))
            _idle_scale = min(1.0, group.size / _idle_min_size)
            pull = signal_config.pull_weight * (
                signal_config.redundancy_weight * max(summary["mean_redundancy"], 0.0)
                + signal_config.idle_usage_pull * _idle_scale * max(0.0, 1.0 - summary["mean_usage"])
                + signal_config.idle_attention_pull * _idle_scale * max(0.0, 1.0 - summary["mean_attention"])
                + signal_config.node_pull_weight * max(summary["mean_pull"], 0.0)
                + signal_config.overlap_pull_weight * overlap_fraction
                + getattr(signal_config, "exclusivity_weight", 0.0)
                  * (1.0 - summary["exclusive_fraction"])
                + size_pull_bonus
            )
            _lvl_node_count = level_node_counts.get(group.level, 1)
            penalty = compute_growth_penalty(
                global_node_count=node_count,
                level_node_count=_lvl_node_count,
                group_size=group.size,
                group_count=group_count,
                level=group.level,
                base_cost=growth_config.base_cost,
                global_node_exponent=growth_config.global_node_exponent,
                level_node_exponent=growth_config.level_node_exponent,
                group_size_exponent=growth_config.group_size_exponent,
                group_exponent=growth_config.group_exponent,
                level_exponent=growth_config.level_exponent,
            )
            # Soft-budget pressure: growth penalty ramps up as active nodes
            # approach the soft_node_budget, discouraging unconstrained expansion.
            # This wires soft_node_budget/hard_node_budget (previously computed but
            # never used) into the actual signal path.
            _sb = growth_config.soft_node_budget
            _hb = growth_config.hard_node_budget
            if _hb > 0:
                # Ramp starts at half the soft budget so the curve is smooth through
                # the soft boundary — no hard switch-on at exactly _sb.
                _ramp_start = max(1, _sb // 2)
                _ramp_span = max(_hb - _ramp_start, 1)
                _over = max(0.0, (node_count - _ramp_start) / _ramp_span)
                penalty *= 1.0 + min(2.0, _over ** 2)
            net_pressure = compute_net_pressure(push=push, pull=pull, growth_penalty=penalty)
            # Dead sentinel threshold checks.
            _dead_ids = group.all_dead_node_ids()
            _dead_node_id: str | None = _dead_ids[0] if _dead_ids else None
            _dead_node = state.nodes.get(_dead_node_id) if _dead_node_id else None
            _dead_activity = (
                (_dead_node.usage_ema + _dead_node.attention_ema) if _dead_node else 0.0
            )
            _ptl_decay = float(
                getattr(signal_config, "promote_threshold_level_decay", 1.0)
            )
            _effective_promote_threshold = float(signal_config.promote_threshold) * (
                _ptl_decay ** group.level
            )
            _wake_dead_pressure = (
                _dead_activity - float(signal_config.dead_wake_threshold)
                if _dead_node is not None
                else -float(signal_config.dead_wake_threshold)
            )
            _swap_candidate: str | None = None
            if _dead_node_id:
                for _nid in group.node_ids:
                    if _nid == _dead_node_id or _nid == group.anchor_node_id:
                        continue
                    _n = state.nodes.get(_nid)
                    if _n and (_n.usage_ema + _n.attention_ema) < signal_config.dead_drop_threshold:
                        _swap_candidate = _nid
                        break
            signals.append(
                GroupSignals(
                    group_id=group.group_id,
                    level=group.level,
                    usage=summary["mean_usage"],
                    push=push,
                    pull=pull,
                    growth_penalty=penalty,
                    net_pressure=net_pressure,
                    # Continuous pressures: positive = action warranted.
                    wake_pressure=net_pressure - float(signal_config.node_wake_threshold),
                    promote_pressure=net_pressure - _effective_promote_threshold,
                    retire_pressure=float(signal_config.node_retire_threshold) - net_pressure,
                    demote_pressure=float(signal_config.demote_threshold) - net_pressure,
                    wake_dead_pressure=_wake_dead_pressure,
                    metadata=summary,
                    dead_node_id=_dead_node_id,
                    dead_node_activity=_dead_activity,
                    swap_candidate_id=_swap_candidate,
                )
            )
        return signals


class ThresholdBandEdits:
    name = "threshold_band"

    def propose_edits(
        self,
        state: GraphState,
        signals: list[GroupSignals],
        grouping_config: GroupingConfig,
        automation_config: AutomationConfig,
        graph_config: GraphConfig | None = None,
    ) -> list[EditProposal]:
        proposals: list[EditProposal] = []
        push_strategy = graph_config.push_node_strategy if graph_config else "first_member"
        connectivity_mode = (
            graph_config.connectivity_mode if graph_config else "previous_groups_only"
        )
        level_fanout = grouping_config.level_fanout

        # ── Two-tier growth selection ─────────────────────────────────────────
        # Tier 1 — "families that popped up": groups whose co-fire coherence has
        #   crossed the cofire_threshold.  These are genuine co-activation families
        #   and get priority proposal slots, ranked purely by |net_pressure|.
        # Tier 2 — background growth: groups below the cofire threshold.  They can
        #   still grow, but their effective rank is scaled by how coherent they are
        #   relative to the threshold (the "granularity metric").  A group at half
        #   the threshold competes at half the pressure; a group near zero competes
        #   at tier2_growth_floor × pressure.  This lets nascent families grow at a
        #   pace that naturally follows their own coherence signal rather than being
        #   completely frozen or unconstrained.
        cofire_threshold = max(grouping_config.cofire_threshold, 1e-9)
        tier2_floor: float = getattr(grouping_config, "tier2_growth_floor", 0.2)

        tier1: list[tuple[GroupSignals, float]] = []
        tier2: list[tuple[GroupSignals, float]] = []
        for _sig in signals:
            _group = state.groups.get(_sig.group_id)
            _cs = _group.cofire_strength if _group is not None else 0.0
            if _cs >= cofire_threshold:
                tier1.append((_sig, abs(_sig.net_pressure)))
            else:
                _granularity = max(_cs / cofire_threshold, tier2_floor)
                tier2.append((_sig, abs(_sig.net_pressure) * _granularity))

        tier1.sort(key=lambda x: x[1], reverse=True)
        tier2.sort(key=lambda x: x[1], reverse=True)

        limit = automation_config.proposal_limit
        # Tier-1 share proportional to its fraction of total absolute pressure.
        _t1_pressure = sum(abs(s.net_pressure) for s, _ in tier1) if tier1 else 0.0
        _t2_pressure = sum(abs(s.net_pressure) for s, _ in tier2) if tier2 else 0.0
        _total_pressure = _t1_pressure + _t2_pressure
        _t1_share = (_t1_pressure / _total_pressure) if _total_pressure > 1e-9 else 0.5
        _t1_share = max(1.0 / max(limit, 1), min(1.0, _t1_share))
        tier1_max = max(1, round(_t1_share * limit))
        tier1_used = min(len(tier1), tier1_max)
        tier2_budget = limit - tier1_used

        ordered = [s for s, _ in tier1[:tier1_used]] + [s for s, _ in tier2[:tier2_budget]]

        for signal in ordered:
            group = state.groups[signal.group_id]
            anchor_node_id = group.anchor_node_id or select_anchor_node(
                group, nodes=state.nodes, strategy=push_strategy
            )
            if (
                signal.promote_pressure > 0
                and anchor_node_id is not None
                and group.pushed_node_id is None
            ):
                # Push takes priority over same-level growth: promote_pressure > 0
                # means the group has enough sustained signal to earn a new level.
                if connectivity_mode == "level_fanout" and level_fanout > 1:
                    top_signals = sorted(signals, key=lambda s: s.net_pressure, reverse=True)
                    source_group_ids = [
                        s.group_id for s in top_signals[:level_fanout] if s.level == signal.level
                    ] or [group.group_id]
                else:
                    source_group_ids = [group.group_id]
                proposals.append(
                    EditProposal(
                        action="push_node",
                        group_id=signal.group_id,
                        level=signal.level,
                        score=signal.promote_pressure,
                        reason="sustained_high_pressure_pushing_anchor_to_next_level",
                        payload={
                            "anchor_node_id": anchor_node_id,
                            "source_group_ids": source_group_ids,
                            "connectivity_mode": connectivity_mode,
                            "level_fanout": level_fanout,
                        },
                    )
                )
            elif signal.wake_pressure > 0:
                proposals.append(
                    EditProposal(
                        action="add_node",
                        group_id=signal.group_id,
                        level=signal.level,
                        score=signal.wake_pressure,
                        reason="sustained_high_pressure_adding_node_at_same_level",
                        payload={
                            "source_group_ids": [signal.group_id],
                        },
                    )
                )
            elif signal.retire_pressure > 0 and group.size > 1:
                # group.size > 1 is a structural minimum — a group needs at least
                # its anchor to exist; retiring below that is meaningless.
                proposals.append(
                    EditProposal(
                        action="prune_node",
                        group_id=signal.group_id,
                        level=signal.level,
                        score=signal.retire_pressure,
                        reason="sustained_low_pressure_pruning_weakest_node",
                    )
                )
            elif signal.demote_pressure > 0 and group.pushed_node_id is not None:
                proposals.append(
                    EditProposal(
                        action="pull_node",
                        group_id=signal.group_id,
                        level=signal.level,
                        score=signal.demote_pressure,
                        reason="sustained_low_pressure_pulling_node_from_next_level",
                    )
                )
            # Sentinel too active → group needs more capacity at the same level.
            elif signal.wake_dead_pressure > 0 and signal.dead_node_id is not None:
                proposals.append(
                    EditProposal(
                        action="add_node",
                        group_id=signal.group_id,
                        level=signal.level,
                        score=signal.wake_dead_pressure,
                        reason="sentinel_activity_above_threshold_adding_node",
                        payload={"source_group_ids": [signal.group_id]},
                    )
                )
        # Dead sentinel swaps: active node dropped to floor level → transfer sentinel role.
        for signal in ordered:
            if signal.swap_candidate_id and signal.dead_node_id:
                proposals.append(
                    EditProposal(
                        action="swap_dead_node",
                        group_id=signal.group_id,
                        level=signal.level,
                        score=1.0,
                        reason="active_node_dropped_to_dead_floor_level",
                        payload={
                            "old_dead_node_id": signal.dead_node_id,
                            "new_dead_node_id": signal.swap_candidate_id,
                        },
                    )
                )
        return proposals


class QuickValidationGuard:
    name = "quick_val_guard"

    def validate(self, proposal: EditProposal, context: ControllerContext) -> ValidationDecision:
        growth_actions = {"add_node", "push_node"}
        # For growth proposals check val/train gap against tolerance.
        # validation_score is the signed headroom: positive = accepted (margin
        # available), negative = rejected (overshoot amount, as a negative value).
        # The magnitude tells downstream consumers how confident the decision is.
        if proposal.action in growth_actions:
            loss_gap = context.val_loss - context.train_loss
            acc_gap = context.train_accuracy - context.val_accuracy
            # Headroom: how far each gap sits below its tolerance.  Negative when
            # the gap has exceeded tolerance; zero when exactly at the limit.
            loss_headroom = (
                context.accept_loss_increase - loss_gap
                if context.train_loss > 0
                else context.accept_loss_increase
            )
            acc_headroom = (
                context.accept_accuracy_drop - acc_gap
                if context.train_accuracy > 0
                else context.accept_accuracy_drop
            )
            # The binding constraint is whichever gap is closest to (or past) its limit.
            headroom = min(loss_headroom, acc_headroom)
            if headroom <= 0.0:
                reason = (
                    "validation_guard_rejected_growth_due_to_loss_gap"
                    if loss_headroom <= acc_headroom
                    else "validation_guard_rejected_growth_due_to_accuracy_gap"
                )
                return ValidationDecision(validation_score=headroom, reason=reason)
            return ValidationDecision(validation_score=headroom, reason="validation_guard_passed")
        return ValidationDecision(validation_score=1.0, reason="validation_guard_passed")


class AutomationRegistry:
    def __init__(self) -> None:
        cofire_review = CofireOverlapReview()
        self.grouping_policies = {
            CofireOverlapReview.name: cofire_review,
            "attention_knn": cofire_review,
        }
        self.signal_policies = {
            WeightedPushPullSignals.name: WeightedPushPullSignals(),
        }
        self.edit_policies = {
            ThresholdBandEdits.name: ThresholdBandEdits(),
        }
        self.validation_policies = {
            QuickValidationGuard.name: QuickValidationGuard(),
        }

    def build(self, config: AutomationConfig) -> AutomationBundle:
        return AutomationBundle(
            grouping=self.grouping_policies[config.grouping_policy],
            signals=self.signal_policies[config.signal_policy],
            edits=self.edit_policies[config.edit_policy],
            validation=self.validation_policies[config.validation_policy],
        )
