from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class NodeState:
    node_id: str
    level: int
    member_group_ids: list[str] = field(default_factory=list)
    source_group_ids: list[str] = field(default_factory=list)
    dead_for_group_ids: list[str] = field(default_factory=list)
    usage_ema: float = 0.0
    push_ema: float = 0.0
    pull_ema: float = 0.0
    novelty_ema: float = 0.0
    saturation_ema: float = 0.0
    redundancy_ema: float = 0.0
    cofire_ema: float = 0.0
    attention_ema: float = 0.0
    active: bool = True
    dead: bool = False


@dataclass(slots=True)
class GroupState:
    """Runtime snapshot of one co-activation group.

    **Naming note — ``dead_node_ids`` and ``shared_dead_node_ids``:**
    Despite the name, these nodes are *active* in the mask (``active_mask=1``).
    They hold the *sentinel* role — the node selected as the directional
    bridge between the two most divergent poles of the group.  The field is
    called "dead" for historical reasons: sentinels are excluded from the
    normal grow/prune selection loop, much like ghost (truly dead) nodes.
    Use ``all_dead_node_ids()`` to iterate all sentinel nodes regardless of
    whether they are owned by this group or shared with another.
    """

    group_id: str
    level: int
    node_ids: list[str] = field(default_factory=list)
    dead_node_ids: list[str] = field(default_factory=list)       # sentinel nodes owned by this group
    shared_dead_node_ids: list[str] = field(default_factory=list)  # sentinels shared with siblings
    anchor_node_id: str | None = None
    pushed_node_id: str | None = None
    parent_group_id: str | None = None
    previous_group_ids: list[str] = field(default_factory=list)
    overlap_group_ids: list[str] = field(default_factory=list)
    cohesion: float = 0.0
    separation: float = 0.0
    cofire_strength: float = 0.0
    attention_strength: float = 0.0
    capacity_pressure: float = 0.0
    cooldown_until_epoch: int = 0
    class_coherence: float = 0.0
    preferred_class: int = -1

    @property
    def size(self) -> int:
        return len(self.node_ids)

    @property
    def dead_size(self) -> int:
        return len(self.dead_node_ids)

    @property
    def shared_dead_size(self) -> int:
        return len(self.shared_dead_node_ids)

    def all_dead_node_ids(self) -> list[str]:
        return list(dict.fromkeys(self.dead_node_ids + self.shared_dead_node_ids))


@dataclass(slots=True)
class LevelState:
    level: int
    group_ids: list[str] = field(default_factory=list)
    pushed_node_ids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ProjectionState:
    source_group_ids: list[str]
    target_node_id: str
    target_level: int


@dataclass(slots=True)
class GraphState:
    nodes: dict[str, NodeState] = field(default_factory=dict)
    groups: dict[str, GroupState] = field(default_factory=dict)
    levels: dict[int, LevelState] = field(default_factory=dict)
    projections: list[ProjectionState] = field(default_factory=list)

    def total_nodes(self) -> int:
        return len(self.nodes)

    def active_nodes(self) -> int:
        return sum(1 for node in self.nodes.values() if node.active)

    def dead_nodes(self) -> int:
        return sum(1 for node in self.nodes.values() if node.dead)


@dataclass(slots=True)
class GroupSignals:
    group_id: str
    level: int
    usage: float
    push: float
    pull: float
    growth_penalty: float
    net_pressure: float
    # Continuous pressure scores — positive means the action is warranted,
    # negative means it is not.  Replacing the old hard-gated booleans so
    # every decision is a smooth function of the signal, not a threshold flip.
    # wake_pressure:   ema − node_wake_threshold  (grow at same level)
    # promote_pressure: ema − effective_promote_threshold  (push to next level)
    # retire_pressure: node_retire_threshold − ema  (shrink at same level)
    # demote_pressure: demote_threshold − ema  (pull from next level)
    # wake_dead_pressure: dead_node_activity − dead_wake_threshold (activate sentinel)
    wake_pressure: float = 0.0
    promote_pressure: float = 0.0
    retire_pressure: float = 0.0
    demote_pressure: float = 0.0
    wake_dead_pressure: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)
    dead_node_id: str | None = None
    dead_node_activity: float = 0.0
    swap_candidate_id: str | None = None


@dataclass(slots=True)
class EditProposal:
    action: str
    group_id: str
    level: int
    score: float
    reason: str
    payload: dict[str, Any] = field(default_factory=dict)


class ValidationDecision:
    """Outcome of a validation check.

    ``validation_score`` is a signed float: positive → accept, negative →
    reject.  The magnitude reflects how far the proposal sits from the
    boundary — a large positive score means comfortable headroom, a large
    negative means a clear violation.  ``accepted`` is derived so all
    existing callers that check ``if not decision.accepted`` keep working.

    Not a dataclass so the property can coexist with ``__slots__``.
    """

    __slots__ = ("validation_score", "reason", "score_delta", "metrics")

    def __init__(
        self,
        validation_score: float,
        reason: str,
        score_delta: float = 0.0,
        metrics: dict[str, float] | None = None,
    ) -> None:
        self.validation_score = validation_score
        self.reason = reason
        self.score_delta = score_delta
        self.metrics: dict[str, float] = metrics if metrics is not None else {}

    @property
    def accepted(self) -> bool:
        """True when validation_score > 0 (proposal is within acceptable bounds)."""
        return self.validation_score > 0.0


def average(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def compute_cohesion(usages: list[float], tightness: float) -> float:
    if len(usages) < 2:
        return 1.0
    center = average(usages)
    spread = average([abs(value - center) for value in usages])
    return max(0.0, 1.0 - (spread / max(tightness, 1e-6)))


def compute_net_pressure(push: float, pull: float, growth_penalty: float) -> float:
    return push - pull - growth_penalty


def compute_growth_penalty(
    global_node_count: int,
    level_node_count: int,
    group_size: int,
    group_count: int,
    level: int,
    base_cost: float,
    global_node_exponent: float,
    level_node_exponent: float,
    group_size_exponent: float,
    group_exponent: float,
    level_exponent: float,
) -> float:
    global_term = max(global_node_count, 1) ** (global_node_exponent - 1.0)
    level_term = max(level_node_count, 1) ** (level_node_exponent - 1.0)
    group_size_term = max(group_size, 1) ** (group_size_exponent - 1.0)
    group_term = max(group_count, 1) ** (group_exponent - 1.0)
    depth_term = max(level + 1, 1) ** (level_exponent - 1.0)
    return base_cost * global_term * level_term * group_size_term * group_term * depth_term


def summarize_group(group: GroupState, nodes: dict[str, NodeState]) -> dict[str, float]:
    group_nodes = [nodes[node_id] for node_id in group.node_ids if node_id in nodes]
    dead_nodes = [nodes[node_id] for node_id in group.all_dead_node_ids() if node_id in nodes]
    # Sentinel nodes are active members (active_mask=1) that also appear in dead_node_ids.
    # Deduplicate for signals that span all tracked nodes so the sentinel's values are
    # not counted twice in the push/pull averages.
    seen_ids: set[str] = set()
    all_tracked_nodes: list[NodeState] = []
    for node in group_nodes + dead_nodes:
        if node.node_id not in seen_ids:
            all_tracked_nodes.append(node)
            seen_ids.add(node.node_id)
    return {
        "size": float(group.size),
        "dead_size": float(group.dead_size),
        "shared_dead_size": float(group.shared_dead_size),
        "mean_usage": average([node.usage_ema for node in group_nodes]),
        "mean_dead_usage": average([node.usage_ema for node in dead_nodes]),
        "mean_push": average([node.push_ema for node in all_tracked_nodes]),
        "mean_pull": average([node.pull_ema for node in all_tracked_nodes]),
        "mean_novelty": average([node.novelty_ema for node in group_nodes]),
        "mean_saturation": average([node.saturation_ema for node in group_nodes]),
        "mean_redundancy": average([node.redundancy_ema for node in group_nodes]),
        "mean_cofire": average([node.cofire_ema for node in group_nodes]),
        "mean_attention": average([node.attention_ema for node in group_nodes]),
        "overlap_count": float(len(group.overlap_group_ids)),
        # exclusive_fraction: mean of 1/membership_count across active member nodes.
        # 1.0 = every node belongs only to this group (fully exclusive).
        # 0.5 = every node is shared with exactly one other group.
        # 0.33 = every node is shared across three groups.
        # Used by exclusivity_weight pull term to discourage node sharing.
        "exclusive_fraction": average(
            [1.0 / max(1, len(node.member_group_ids)) for node in group_nodes]
        ) if group_nodes else 1.0,
        "class_coherence": group.class_coherence,
    }


def select_anchor_node(
    group: GroupState,
    nodes: dict[str, NodeState] | None = None,
    strategy: str = "first_member",
) -> str | None:
    if not group.node_ids:
        return None
    if strategy == "highest_usage" and nodes:
        return max(group.node_ids, key=lambda nid: nodes[nid].usage_ema if nid in nodes else 0.0)
    # "first_member" (default) and any unrecognised strategy
    return group.node_ids[0]
