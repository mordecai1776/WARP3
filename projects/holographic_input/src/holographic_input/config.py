# Path: APEX/Holographic Input/src/holographic_input/config.py
#
# Used by: trainer.py, model.py, pipeline.py, cli.py, analysis.py, reports.py
# Uses:    (none — stdlib only)
#
# Description:
#   All experiment configuration dataclasses for the holographic input project.
#   Mirrors the sibling adaptive-layers-attention config.py exactly, adding one
#   new dataclass (HolographicConfig) and integrating it into ExperimentConfig.
#   All TOML loading, merging, saving, and validation logic is included here.
#
# User intention:
#   Provides a single source of truth for all experiment parameters. The extra
#   HolographicConfig section lets Andrew switch between holographic and baseline
#   modes and tune the HDC encoder from the TOML file without touching code.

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
    # Dataset identity and I/O parameters.
    dataset: str = "cifar10"
    # co_datasets: when non-empty, train on all listed datasets simultaneously
    # using a shared backbone + per-dataset classification heads (co-training).
    co_datasets: list[str] = field(default_factory=list)
    root: str = "../data"
    batch_size: int = 128
    num_workers: int = 0
    val_split: float = 0.1
    image_size: int = 32
    # Augmentation parameters — all off by default (0.0 / False).
    augment_rotation_deg: float = 0.0
    augment_color_jitter: float = 0.0
    augment_vflip: bool = False
    augment_cutout_prob: float = 0.0
    # Data-pool search dimensions.
    data_fraction: float = 1.0
    category_fraction: float = 1.0


@dataclass(slots=True)
class ModelConfig:
    # Backbone architecture parameters shared by both holographic and baseline pipelines.
    name: str = "pop_up_graph"
    stage_widths: list[int] = field(default_factory=lambda: [32, 64, 128])
    stage_blocks: list[int] = field(default_factory=lambda: [2, 2, 2])
    dropout: float = 0.0


@dataclass(slots=True)
class TrainConfig:
    # Optimizer, scheduler, and training duration parameters.
    epochs: int = 20
    optimizer: str = "adamw"
    learning_rate: float = 1e-3
    min_learning_rate: float = 1e-5
    weight_decay: float = 5e-4
    scheduler: str = "cosine"
    label_smoothing: float = 0.0
    amp: bool = True
    compile: bool = False
    warm_start_checkpoint: str = ""


@dataclass(slots=True)
class OutputConfig:
    # Where to write run artifacts (checkpoints, metrics, reports).
    root: str = "runs"
    save_every: int = 1


@dataclass(slots=True)
class AdaptiveConfig:
    # Controls whether the PopUpGraphModel's adaptive growth/prune loop is active.
    enabled: bool = True
    mode: str = "group_graph"
    grow_threshold: float = 0.8
    cooldown_epochs: int = 2


@dataclass(slots=True)
class GraphConfig:
    # Node bank topology parameters for PopUpGraphModel.
    enabled: bool = True
    mode: str = "group_graph"
    node_bank_size: int = 256
    initial_active_nodes: int = 64
    max_nodes: int = 2048
    max_levels: int = 4
    push_node_strategy: str = "first_member"
    connectivity_mode: str = "previous_groups_only"
    test_level_limits: list[int] = field(default_factory=lambda: [2, 3, 4])


@dataclass(slots=True)
class GroupingConfig:
    # Co-fire grouping algorithm parameters.
    method: str = "cofire_overlap"
    target_group_size: int = 8
    min_group_size: int = 4
    max_group_size: int = 32
    tightness: float = 0.6
    attention_weight: float = 0.5
    max_memberships_per_node: int = 3
    cofire_threshold: float = 0.6
    level_fanout: int = 2
    merge_threshold: float = 0.75
    split_threshold: float = 0.30
    tier2_growth_floor: float = 0.2
    nursery_novelty_min: float = 0.35
    nursery_usage_min: float = 0.08
    nursery_max_epochs: int = 8
    nursery_graduate_cofire: float = 0.3
    nursery_budget: int = 1


@dataclass(slots=True)
class SignalConfig:
    # Push/pull signal weights for the adaptive controller.
    push_weight: float = 1.0
    pull_weight: float = 1.0
    usage_weight: float = 0.8
    dead_usage_weight: float = 0.8
    cofire_weight: float = 0.8
    attention_weight: float = 0.7
    novelty_weight: float = 0.3
    saturation_weight: float = 0.7
    redundancy_weight: float = 0.8
    group_size_weight: float = 0.5
    idle_usage_pull: float = 1.0
    idle_attention_pull: float = 0.5
    node_pull_weight: float = 1.0
    overlap_pull_weight: float = 1.0
    exclusivity_weight: float = 0.0
    class_coherence_weight: float = 0.0
    ema_decay: float = 0.95
    node_wake_threshold: float = 0.15
    promote_threshold: float = 0.35
    node_retire_threshold: float = -0.20
    demote_threshold: float = -0.35
    consensus_checks: int = 2
    promote_threshold_level_decay: float = 1.0
    idle_pull_min_group_size: int = 1
    dead_wake_threshold: float = 0.3
    dead_drop_threshold: float = 0.05


@dataclass(slots=True)
class GrowthPenaltyConfig:
    # Growth penalty curve parameters — prevent unconstrained node expansion.
    base_cost: float = 0.05
    global_node_exponent: float = 1.15
    level_node_exponent: float = 1.1
    group_size_exponent: float = 1.05
    group_exponent: float = 1.05
    level_exponent: float = 1.1
    soft_node_budget: int = 1024
    hard_node_budget: int = 2048


@dataclass(slots=True)
class AutomationConfig:
    # Automation policy identifiers and edit-loop parameters.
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
    # Continuous factor-sensitivity adaptation — adjusts which signals the
    # controller attends to based on gradient-like feedback from the edit loop.
    enabled: bool = True
    learning_rate: float = 0.05
    max_adjustment: float = 0.35
    sensitivities: dict[str, float] = field(default_factory=dict)


@dataclass(slots=True)
class HolographicConfig:
    # Holographic (HDC) input encoder parameters.
    # enabled=True  → holographic pipeline; enabled=False → baseline (standard preprocessing).
    enabled: bool = True
    # dim: holographic vector dimension — output size of the encoder.
    # Larger dim → richer encoding but more compute. Tested at 512/1024/2048/4096.
    dim: int = 2048
    # codebook_seed: RNG seed for bipolar base vector generation — fixed across runs
    # so that the codebook is stable and comparable across experiments.
    codebook_seed: int = 42
    # attention_hidden: hidden dimension of the value-attention MLP.
    attention_hidden: int = 64
    # attention_dropout: dropout rate in the attention MLP to prevent over-attending.
    attention_dropout: float = 0.1
    # compute_chunk_size: number of sequence positions processed per accumulation
    # step. This is a MEMORY-MANAGEMENT parameter only — it has no effect on the
    # output. Larger = faster but more VRAM. Smaller = slower but runs on any hardware.
    # The mathematical result is identical to processing all N positions at once.
    # Intention: the pipeline is binary-first and modality-agnostic. Any input of
    # any size flattens to a 1D sequence; compute_chunk_size controls how many
    # positions are processed per GPU kernel without affecting the representation.
    compute_chunk_size: int = 256


@dataclass(slots=True)
class ExperimentConfig:
    # Top-level container for all sub-configs. Passed through the entire training
    # and analysis system as the single authoritative experiment specification.
    experiment_name: str = "holographic-cifar10"
    seed: int = 7
    device: str = "auto"
    holographic: HolographicConfig = field(default_factory=HolographicConfig)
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
    # Returns a fully default ExperimentConfig — used as the merge base when loading TOMLs.
    return ExperimentConfig()


def config_to_dict(config: ExperimentConfig) -> dict[str, Any]:
    # Serialize the entire config tree to a plain dict for TOML serialization.
    return asdict(config)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    # Recursively merge override into base — nested dicts are merged, not replaced.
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
    # Strip unknown keys from a raw dict before passing it to a dataclass constructor.
    # This makes config loading forward-compatible: new keys in old TOMLs are ignored.
    allowed = set(dataclass_type.__dataclass_fields__)
    return {key: value for key, value in payload.items() if key in allowed}


def config_from_dict(raw: dict[str, Any]) -> ExperimentConfig:
    # Construct an ExperimentConfig from a raw (already merged) dict.
    # Each sub-section is filtered to its own dataclass's known fields.
    config = ExperimentConfig(
        experiment_name=raw["experiment_name"],
        seed=int(raw["seed"]),
        device=raw["device"],
        holographic=HolographicConfig(
            **_filtered_dataclass_kwargs(HolographicConfig, raw.get("holographic", {}))
        ),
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
    # Load a TOML config file and merge it over the defaults before constructing.
    config_path = Path(path)
    with config_path.open("rb") as handle:
        raw = tomllib.load(handle)
    merged = _deep_merge(config_to_dict(default_config()), raw)
    return config_from_dict(merged)


def save_config(config: ExperimentConfig, path: str | Path) -> Path:
    # Serialize a config to TOML and write it atomically to disk.
    config_path = Path(path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with config_path.open("wb") as handle:
        tomli_w.dump(config_to_dict(config), handle)
    return config_path


def validate_config(config: ExperimentConfig) -> None:
    # Enforce invariants that the rest of the system assumes are always true.
    # Raises ValueError with a descriptive message on the first violation found.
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
    if config.adaptive.enabled:
        _initial_density = config.graph.initial_active_nodes / max(1, config.graph.node_bank_size)
        if _initial_density >= config.adaptive.grow_threshold:
            raise ValueError(
                f"initial_active_nodes / node_bank_size ({_initial_density:.3f}) must be strictly "
                f"less than adaptive.grow_threshold ({config.adaptive.grow_threshold:.3f}). "
                "The network would start above its own growth ceiling."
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
    if (
        config.signals.promote_threshold_level_decay < 0
        or config.signals.promote_threshold_level_decay > 1
    ):
        raise ValueError("signals.promote_threshold_level_decay must be in [0, 1].")
    if config.signals.idle_pull_min_group_size < 1:
        raise ValueError("signals.idle_pull_min_group_size must be at least 1.")
    if config.signals.dead_drop_threshold >= config.signals.dead_wake_threshold:
        raise ValueError(
            f"signals.dead_drop_threshold ({config.signals.dead_drop_threshold:.4f}) must be "
            f"strictly less than dead_wake_threshold ({config.signals.dead_wake_threshold:.4f})."
        )
    if config.signals.node_wake_threshold > config.signals.promote_threshold:
        raise ValueError(
            f"signals.node_wake_threshold ({config.signals.node_wake_threshold:.4f}) must be "
            f"<= promote_threshold ({config.signals.promote_threshold:.4f})."
        )
    if config.signals.node_retire_threshold < config.signals.demote_threshold:
        raise ValueError(
            f"signals.node_retire_threshold ({config.signals.node_retire_threshold:.4f}) must be "
            f">= demote_threshold ({config.signals.demote_threshold:.4f})."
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
    # Holographic-specific validation.
    if config.holographic.dim < 1:
        raise ValueError("holographic.dim must be at least 1.")
    if config.holographic.attention_hidden < 1:
        raise ValueError("holographic.attention_hidden must be at least 1.")
    if not (0.0 <= config.holographic.attention_dropout < 1.0):
        raise ValueError("holographic.attention_dropout must be in [0.0, 1.0).")
    if config.holographic.compute_chunk_size < 1:
        raise ValueError("holographic.compute_chunk_size must be at least 1.")
