from __future__ import annotations

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore[no-redef]
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import tomli_w


@dataclass(slots=True)
class DataConfig:
    dataset: str = "cifar10"
    # co_datasets: when non-empty, the trial trains on all listed datasets simultaneously
    # using a shared backbone + per-dataset classification heads (co-training).
    # The first entry is used as the primary dataset for single-dataset compatibility.
    co_datasets: list[str] = field(default_factory=list)
    root: str = "../data"
    batch_size: int = 128
    num_workers: int = 0
    val_split: float = 0.1
    image_size: int = 32
    # Augmentation parameters — all off by default (0.0 / False).
    # Set by the analysis sampler per trial to explore augmentation effects.
    augment_rotation_deg: float = 0.0  # max random rotation in degrees (0 = disabled)
    augment_color_jitter: float = (
        0.0  # strength of brightness/contrast/saturation jitter (0 = disabled)
    )
    augment_vflip: bool = False  # random vertical flip (prob 0.5 when True)
    augment_cutout_prob: float = 0.0  # probability of applying random erasing (0 = disabled)
    # Data-pool search dimensions.
    # data_fraction: fraction of training samples per dataset to use (1.0 = all).
    # category_fraction: fraction of categories per dataset to use (1.0 = all classes).
    #   The first floor(category_fraction * num_classes) classes are kept, labels unchanged.
    data_fraction: float = 1.0
    category_fraction: float = 1.0


@dataclass(slots=True)
class ModelConfig:
    name: str = "pop_up_graph"
    stage_widths: list[int] = field(default_factory=lambda: [32, 64, 128])
    stage_blocks: list[int] = field(default_factory=lambda: [2, 2, 2])
    dropout: float = 0.0


@dataclass(slots=True)
class TrainConfig:
    epochs: int = 20
    optimizer: str = "adamw"
    learning_rate: float = 1e-3
    min_learning_rate: float = 1e-5
    weight_decay: float = 5e-4
    scheduler: str = "cosine"
    label_smoothing: float = 0.0
    amp: bool = True
    compile: bool = False
    warm_start_checkpoint: str = ""  # path to a prior best checkpoint to warm-start from


@dataclass(slots=True)
class OutputConfig:
    root: str = "runs"
    save_every: int = 1


@dataclass(slots=True)
class AdaptiveConfig:
    enabled: bool = True
    mode: str = "group_graph"
    grow_threshold: float = 0.8
    cooldown_epochs: int = 2


@dataclass(slots=True)
class GraphConfig:
    enabled: bool = True
    mode: str = "group_graph"
    node_bank_size: int = 256
    initial_active_nodes: int = 64
    max_nodes: int = 2048
    # Internal allocated level slots. Analysis pop-up trials derive the starting value
    # from max_nodes/node_bank_size, then rebuild upward if node budget allows.
    max_levels: int = 4
    push_node_strategy: str = "first_member"
    connectivity_mode: str = "previous_groups_only"
    test_level_limits: list[int] = field(default_factory=lambda: [2, 3, 4])


@dataclass(slots=True)
class GroupingConfig:
    method: str = "cofire_overlap"
    target_group_size: int = 8
    min_group_size: int = 4
    max_group_size: int = 32
    tightness: float = 0.6
    attention_weight: float = 0.5
    max_memberships_per_node: int = 3
    cofire_threshold: float = 0.6
    level_fanout: int = 2
    merge_threshold: float = 0.75  # cofire_strength above which overlapping groups should merge
    split_threshold: float = 0.30  # cohesion below which a large group should split
    # Two-tier growth: groups with cofire_strength >= cofire_threshold are "Tier 1" —
    # they get priority proposal slots and grow at full rate.  Groups below that
    # threshold are "Tier 2" — background families whose effective growth pressure is
    # scaled by (cofire_strength / cofire_threshold), floored at tier2_growth_floor.
    # This lets weakly-coherent groups still grow, but at a pace proportional to how
    # much they have actually "popped up" as a coherent family.
    tier2_growth_floor: float = 0.2  # minimum granularity scale for Tier 2 groups (0 = silence them)
    # Nursery — new family bootstrapping.
    # Groups whose nodes show high novelty + usage but haven't yet formed coherent
    # co-fire patterns get a protected proposal budget each epoch, separate from the
    # main Tier-1/Tier-2 structural edit budget.  This ensures a fledgling family
    # can grow before it has any co-fire history to compete with.
    nursery_novelty_min: float = 0.35   # min novelty_ema for a node to qualify as a seed
    nursery_usage_min: float = 0.08     # min usage_ema for the seed node
    nursery_max_epochs: int = 8         # epochs a nursery group is protected before expiry
    nursery_graduate_cofire: float = 0.3  # cofire_strength at which group graduates to Tier 2/1
    nursery_budget: int = 1             # max nursery proposals per epoch


@dataclass(slots=True)
class SignalConfig:
    push_weight: float = 1.0
    pull_weight: float = 1.0
    usage_weight: float = 0.8
    # Independent weight for dead-node usage contribution to push.
    dead_usage_weight: float = 0.8
    # Independent weight for co-fire contribution to push.
    cofire_weight: float = 0.8
    attention_weight: float = 0.7
    novelty_weight: float = 0.3
    saturation_weight: float = 0.7
    redundancy_weight: float = 0.8
    group_size_weight: float = 0.5
    # Coefficients for the two baseline pull terms: (1 - mean_usage) and (1 - mean_attention).
    # At 0.0 these terms vanish, letting push dominate early in training.
    # At 1.0 (default) they maintain inertia against premature growth.
    idle_usage_pull: float = 1.0
    idle_attention_pull: float = 0.5
    # Weight for the per-node pull signal (mean_pull EMA from the node itself).
    node_pull_weight: float = 1.0
    # Weight for the overlap-fraction pull term (how many peer groups share this group).
    overlap_pull_weight: float = 1.0
    # Node exclusivity pressure: pull term proportional to how much a group's nodes
    # are shared with other groups.  0.0 = no exclusivity pressure (nodes may be freely
    # shared); higher values push groups toward owning their nodes exclusively.
    # Computed as exclusivity_weight * (1 - exclusive_fraction), where exclusive_fraction
    # is the mean of 1/membership_count across the group's nodes (1.0 = all nodes owned
    # exclusively, 0.33 = all nodes shared across 3 groups).
    exclusivity_weight: float = 0.0
    # Class coherence weight: push bonus for groups whose nodes are strongly aligned
    # with a single output class (derived from classifier weight columns).
    # 0.0 = disabled; higher values reward groups that have "chosen" a class.
    # class_coherence is computed as 1 - H(class_distribution) / log(num_classes),
    # where H is Shannon entropy over the group's aggregated absolute classifier weights.
    class_coherence_weight: float = 0.0
    ema_decay: float = 0.95
    node_wake_threshold: float = 0.15
    promote_threshold: float = 0.35
    node_retire_threshold: float = -0.20
    demote_threshold: float = -0.35
    consensus_checks: int = 2
    promote_threshold_level_decay: float = 1.0  # promote_threshold *= decay^level (1.0 = no decay)
    idle_pull_min_group_size: int = 1           # groups smaller than this get scaled-down idle pull
    # Dead sentinel thresholds — the sentinel is the least active active node in each group.
    # dead_wake_threshold: sentinel activity above this → propose adding a new node.
    # dead_drop_threshold: active node activity below this → it becomes the new sentinel,
    #                       old sentinel is retired to the inactive pool.
    dead_wake_threshold: float = 0.3
    dead_drop_threshold: float = 0.05


@dataclass(slots=True)
class GrowthPenaltyConfig:
    base_cost: float = 0.05
    global_node_exponent: float = 1.15   # penalty from total network node count
    level_node_exponent: float = 1.1     # penalty from nodes at THIS group's level
    group_size_exponent: float = 1.05    # penalty from this group's own member count
    group_exponent: float = 1.05
    level_exponent: float = 1.1
    soft_node_budget: int = 1024
    hard_node_budget: int = 2048


@dataclass(slots=True)
class AutomationConfig:
    grouping_policy: str = "cofire_overlap"
    signal_policy: str = "weighted_push_pull"
    edit_policy: str = "threshold_band"
    validation_policy: str = "quick_val_guard"
    proposal_limit: int = 4
    cooldown_epochs: int = 2
    accept_loss_increase: float = 0.01
    accept_accuracy_drop: float = 0.002


@dataclass(slots=True)
class FactorAdaptationConfig:
    enabled: bool = True
    learning_rate: float = 0.05
    max_adjustment: float = 0.35
    sensitivities: dict[str, float] = field(default_factory=dict)


@dataclass(slots=True)
class ExperimentConfig:
    experiment_name: str = "group-graph-cifar10"
    seed: int = 7
    device: str = "auto"
    data: DataConfig = field(default_factory=DataConfig)
    model: ModelConfig = field(default_factory=ModelConfig)
    train: TrainConfig = field(default_factory=TrainConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    adaptive: AdaptiveConfig = field(default_factory=AdaptiveConfig)
    graph: GraphConfig = field(default_factory=GraphConfig)
    grouping: GroupingConfig = field(default_factory=GroupingConfig)
    signals: SignalConfig = field(default_factory=SignalConfig)
    growth_penalty: GrowthPenaltyConfig = field(default_factory=GrowthPenaltyConfig)
    automation: AutomationConfig = field(default_factory=AutomationConfig)
    factor_adaptation: FactorAdaptationConfig = field(default_factory=FactorAdaptationConfig)


def default_config() -> ExperimentConfig:
    return ExperimentConfig()


def config_to_dict(config: ExperimentConfig) -> dict[str, Any]:
    return asdict(config)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _filtered_dataclass_kwargs(
    dataclass_type: type[Any], payload: dict[str, Any]
) -> dict[str, Any]:
    allowed = set(dataclass_type.__dataclass_fields__)
    return {key: value for key, value in payload.items() if key in allowed}


def config_from_dict(raw: dict[str, Any]) -> ExperimentConfig:
    config = ExperimentConfig(
        experiment_name=raw["experiment_name"],
        seed=int(raw["seed"]),
        device=raw["device"],
        data=DataConfig(**_filtered_dataclass_kwargs(DataConfig, raw["data"])),
        model=ModelConfig(**_filtered_dataclass_kwargs(ModelConfig, raw["model"])),
        train=TrainConfig(**_filtered_dataclass_kwargs(TrainConfig, raw["train"])),
        output=OutputConfig(**_filtered_dataclass_kwargs(OutputConfig, raw["output"])),
        adaptive=AdaptiveConfig(**_filtered_dataclass_kwargs(AdaptiveConfig, raw["adaptive"])),
        graph=GraphConfig(**_filtered_dataclass_kwargs(GraphConfig, raw["graph"])),
        grouping=GroupingConfig(**_filtered_dataclass_kwargs(GroupingConfig, raw["grouping"])),
        signals=SignalConfig(**_filtered_dataclass_kwargs(SignalConfig, raw["signals"])),
        growth_penalty=GrowthPenaltyConfig(
            **_filtered_dataclass_kwargs(GrowthPenaltyConfig, raw["growth_penalty"])
        ),
        automation=AutomationConfig(
            **_filtered_dataclass_kwargs(AutomationConfig, raw["automation"])
        ),
        factor_adaptation=FactorAdaptationConfig(
            **_filtered_dataclass_kwargs(
                FactorAdaptationConfig, raw.get("factor_adaptation", {})
            )
        ),
    )
    validate_config(config)
    return config


def load_config(path: str | Path) -> ExperimentConfig:
    config_path = Path(path)
    with config_path.open("rb") as handle:
        raw = tomllib.load(handle)
    merged = _deep_merge(config_to_dict(default_config()), raw)
    return config_from_dict(merged)


def save_config(config: ExperimentConfig, path: str | Path) -> Path:
    config_path = Path(path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with config_path.open("wb") as handle:
        tomli_w.dump(config_to_dict(config), handle)
    return config_path


def validate_config(config: ExperimentConfig) -> None:
    if len(config.model.stage_widths) != len(config.model.stage_blocks):
        raise ValueError("model.stage_widths and model.stage_blocks must have the same length.")
    if config.data.val_split < 0 or config.data.val_split >= 1:
        raise ValueError("data.val_split must be in the range [0, 1).")
    if config.train.epochs < 1:
        raise ValueError("train.epochs must be at least 1.")
    if config.output.save_every < 1:
        raise ValueError("output.save_every must be at least 1.")
    if config.grouping.min_group_size < 1:
        raise ValueError("grouping.min_group_size must be at least 1.")
    if config.grouping.min_group_size > config.grouping.max_group_size:
        raise ValueError("grouping.min_group_size must be <= grouping.max_group_size.")
    if config.grouping.target_group_size < config.grouping.min_group_size:
        raise ValueError("grouping.target_group_size must be >= grouping.min_group_size.")
    if config.grouping.target_group_size > config.grouping.max_group_size:
        raise ValueError("grouping.target_group_size must be <= grouping.max_group_size.")
    if config.grouping.max_memberships_per_node < 1:
        raise ValueError("grouping.max_memberships_per_node must be at least 1.")
    if config.graph.initial_active_nodes < 1:
        raise ValueError("graph.initial_active_nodes must be at least 1.")
    if config.graph.initial_active_nodes > config.graph.node_bank_size:
        raise ValueError("graph.initial_active_nodes must be <= graph.node_bank_size.")
    # Only enforce the grow_threshold density check for adaptive models.  Static
    # baselines (full_block, SmallResNet) intentionally start with all nodes active
    # (density = 1.0) — the grow_threshold is irrelevant for them.
    if config.adaptive.enabled:
        _initial_density = config.graph.initial_active_nodes / max(1, config.graph.node_bank_size)
        if _initial_density >= config.adaptive.grow_threshold:
            raise ValueError(
                f"initial_active_nodes / node_bank_size ({_initial_density:.3f}) must be strictly "
                f"less than adaptive.grow_threshold ({config.adaptive.grow_threshold:.3f}). "
                "The network would start above its own growth ceiling and block all add_node proposals."
            )
    if config.graph.node_bank_size > config.graph.max_nodes:
        raise ValueError("graph.node_bank_size must be <= graph.max_nodes.")
    if not config.graph.test_level_limits:
        raise ValueError("graph.test_level_limits must contain at least one level limit.")
    if any(level < 1 for level in config.graph.test_level_limits):
        raise ValueError("graph.test_level_limits entries must be at least 1.")
    if any(level > config.graph.max_levels for level in config.graph.test_level_limits):
        raise ValueError("graph.test_level_limits entries must be <= graph.max_levels.")
    if config.growth_penalty.soft_node_budget > config.growth_penalty.hard_node_budget:
        raise ValueError("growth_penalty.soft_node_budget must be <= hard_node_budget.")
    if config.automation.proposal_limit < 1:
        raise ValueError("automation.proposal_limit must be at least 1.")
    if config.automation.cooldown_epochs < 0:
        raise ValueError("automation.cooldown_epochs must be >= 0.")
    if config.factor_adaptation.learning_rate < 0:
        raise ValueError("factor_adaptation.learning_rate must be >= 0.")
    if config.factor_adaptation.max_adjustment < 0:
        raise ValueError("factor_adaptation.max_adjustment must be >= 0.")
    if config.factor_adaptation.max_adjustment > 1:
        raise ValueError("factor_adaptation.max_adjustment must be <= 1.")
    if config.signals.promote_threshold_level_decay < 0 or config.signals.promote_threshold_level_decay > 1:
        raise ValueError("signals.promote_threshold_level_decay must be in [0, 1].")
    if config.signals.idle_pull_min_group_size < 1:
        raise ValueError("signals.idle_pull_min_group_size must be at least 1.")
    # Threshold ordering: inverting these pairs eliminates one of the two complementary
    # mechanisms, either making both thresholds fire on the same signal or making neither fire.
    if config.signals.dead_drop_threshold >= config.signals.dead_wake_threshold:
        raise ValueError(
            f"signals.dead_drop_threshold ({config.signals.dead_drop_threshold:.4f}) must be "
            f"strictly less than dead_wake_threshold ({config.signals.dead_wake_threshold:.4f}). "
            "Inverted thresholds cause both the swap and the wake to fire on the same node."
        )
    if config.signals.node_wake_threshold > config.signals.promote_threshold:
        raise ValueError(
            f"signals.node_wake_threshold ({config.signals.node_wake_threshold:.4f}) must be "
            f"<= promote_threshold ({config.signals.promote_threshold:.4f}). "
            "If wake > promote, promotion can never fire (it would require crossing a lower "
            "threshold that is not checked first)."
        )
    if config.signals.node_retire_threshold < config.signals.demote_threshold:
        raise ValueError(
            f"signals.node_retire_threshold ({config.signals.node_retire_threshold:.4f}) must be "
            f">= demote_threshold ({config.signals.demote_threshold:.4f}). "
            "Both are negative; retire should be less negative than demote so retirement "
            "requires a stronger negative signal than demotion."
        )
    if config.growth_penalty.global_node_exponent < 1.0:
        raise ValueError("growth_penalty.global_node_exponent must be >= 1.0.")
    if config.growth_penalty.level_node_exponent < 1.0:
        raise ValueError("growth_penalty.level_node_exponent must be >= 1.0.")
    if config.growth_penalty.group_size_exponent < 1.0:
        raise ValueError("growth_penalty.group_size_exponent must be >= 1.0.")
    for name, sensitivity in config.factor_adaptation.sensitivities.items():
        if sensitivity < 0 or sensitivity > 1:
            raise ValueError(
                f"factor_adaptation.sensitivities.{name} must be in the range [0, 1]."
            )
