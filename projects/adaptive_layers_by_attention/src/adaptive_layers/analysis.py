from __future__ import annotations

import json
import math
import os
import random
import shutil
import sys
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import torch

from adaptive_layers.config import ExperimentConfig, default_config, save_config
from adaptive_layers.data import DATASETS
from adaptive_layers.utils import append_jsonl, ensure_dir, now_iso

MODEL_FAMILIES = ("full_block", "pop_up_graph")
MODEL_FAMILY_LABELS = {
    "full_block": "Full Block",
    "pop_up_graph": "Pop Up Graph",
}

DEFAULT_MAX_SCRATCH_TRAININGS = 120
DEFAULT_AUTO_EPOCH_CAP = 36
DEFAULT_MAX_EPOCHS = 1000
TARGET_RUNS_PER_FINGERPRINT = 2
REPEAT_INTERVAL_PER_FAMILY = 5
FULL_BLOCK_NODE_BANK_SIZE = 768
FULL_BLOCK_MAX_LEVELS = 5
DEFAULT_COVERAGE_TARGET = 50  # default target density for research runs

# Optimisation objectives — each is a different way to score a completed trial.
# Higher is always better.  'balanced' is the default and considers all four
# performance dimensions simultaneously.
OPTIMIZATION_OBJECTIVES: dict[str, str] = {
    "accuracy": "Max Accuracy",
    "efficiency": "Accuracy / Active Params (M)",
    "speed": "Accuracy / Training Hour",
    "compact": "Accuracy with Size Penalty",
    "accuracy_speed": "Mixed: Accuracy + Speed",
    "accuracy_size": "Mixed: Accuracy + Compactness",
    "accuracy_efficiency": "Mixed: Accuracy + Efficiency",
    "balanced": "Balanced (Accuracy, Speed, Size, Efficiency)",
}
DEFAULT_OBJECTIVE = "balanced"


@dataclass(frozen=True, slots=True)
class HardwarePlan:
    device: str
    batch_size: int
    num_workers: int
    training_cap: int
    label: str


@dataclass(frozen=True, slots=True)
class SearchParameter:
    name: str
    kind: str
    models: tuple[str, ...]
    minimum: float | None = None
    maximum: float | None = None
    log_scale: bool = False
    choices: tuple[Any, ...] = ()

    def applies_to(self, model_family: str) -> bool:
        return model_family in self.models


@dataclass(slots=True)
class FamilyGoal:
    """Completion targets for one model family within a profile.

    A profile is considered to have a full layout when every family has met all
    three criteria: enough completed trials to trust the distribution, enough
    KDE coverage to trust the parameter-space map, and enough validated top
    configs to confirm the best regions are reproducible.
    """
    min_completed: int = 50
    min_coverage: float = 0.65
    min_validated_configs: int = 3
    validated_score_threshold: float = 0.85


@dataclass(slots=True)
class AnalysisSettings:
    name: str = "default-profile"
    dataset: str = "all"  # always explore all datasets as a search dimension
    data_root: str = "data"
    runs_root: str = "runs"
    max_trials: int = DEFAULT_MAX_SCRATCH_TRAININGS
    random_seed: int = 7
    auto_epoch_cap: int = DEFAULT_AUTO_EPOCH_CAP
    max_epochs: int = DEFAULT_MAX_EPOCHS
    coverage_target: int = DEFAULT_COVERAGE_TARGET
    objective: str = DEFAULT_OBJECTIVE
    archive_threshold_gb: float = 1.0  # start archiving old run dirs when runs/ exceeds this
    # Maximum batch size the hardware can support — drives the sampler's search range.
    # Set from detect_hardware_plan() at settings-creation time so the sampler
    # adapts its range to the actual GPU/CPU rather than a static constant.
    max_batch_size: int = 256
    # User-settable architectural ceilings — prevent the sampler from exploring
    # configurations that are too large for the available hardware or experiment budget.
    # node_bank_size is shared by both families; max_levels applies to full_block only.
    max_node_bank_size: int = 1024
    max_levels: int = 8
    # Per-family completion goals that define what a "full layout" looks like.
    # The profile is considered done when every family meets all three of its
    # targets: enough completed trials, enough parameter-space coverage, and
    # enough validated top configs confirmed with repeats.
    goals: dict[str, Any] = field(default_factory=lambda: {
        "pop_up_graph": FamilyGoal(
            min_completed=80,
            min_coverage=0.65,
            min_validated_configs=3,
            validated_score_threshold=0.85,
        ),
        "full_block": FamilyGoal(
            min_completed=30,
            min_coverage=0.60,
            min_validated_configs=3,
            validated_score_threshold=0.85,
        ),
    })


def recommend_max_trials(total_epoch_budget: int) -> int:
    # Given total epochs, recommend trial count to allow reasonable per-trial epochs.
    # Aim for 6-12 epochs per trial; if budget is small, reduce trial count.
    # No hard ceiling — the KDE coverage system is the adaptive stopping criterion.
    budget = max(4, int(total_epoch_budget))
    target_per_trial = 8
    return max(4, budget // target_per_trial)


def detect_hardware_plan(total_epoch_budget: int = DEFAULT_AUTO_EPOCH_CAP) -> HardwarePlan:
    cpu_count = max(1, os.cpu_count() or 1)
    # Half the logical cores — scales continuously with hardware.
    # On Windows, DataLoader workers communicate via named pipes.  The old cap of
    # 2 was overly conservative; 6 is safe on modern Windows and avoids the
    # bottleneck that was leaving the GPU idle between batches.
    num_workers = max(0, cpu_count // 2)
    if sys.platform == "win32":
        # Windows multiprocessing DataLoader workers are unreliable — pipe and
        # semaphore limits cause [Errno 22] / UnpicklingError under load.
        num_workers = 0
    budget = max(4, int(total_epoch_budget))
    recommended_trials = recommend_max_trials(budget)
    target_per_trial_epochs = max(4, (budget + recommended_trials - 1) // recommended_trials)

    if torch.cuda.is_available():
        properties = torch.cuda.get_device_properties(0)
        memory_gb = properties.total_memory / float(1024**3)
        # Smooth batch_size: ~12 samples per GB of VRAM, rounded to the nearest power of two.
        # Scales continuously with available memory — no tier breakpoints, no hard ceiling.
        batch_size = _round_pow2(max(8.0, memory_gb * 12.0), lo=8)
        return HardwarePlan(
            device="cuda",
            batch_size=batch_size,
            num_workers=num_workers,
            training_cap=max(4, target_per_trial_epochs),
            label=f"GPU: {properties.name} ({memory_gb:.1f} GB)",
        )

    mps_backend = getattr(torch.backends, "mps", None)
    if mps_backend is not None and mps_backend.is_available():
        # MPS shares system RAM.  Use psutil to estimate available memory if possible;
        # fall back to a cpu_count-proportional estimate so it still scales with hardware.
        try:
            import psutil

            system_ram_gb = psutil.virtual_memory().total / float(1024**3)
        except Exception:
            system_ram_gb = cpu_count * 2.0  # rough estimate: ~2 GB per logical core
        # MPS can typically use ~40% of system RAM for batch data (~4.8 samples/GB).
        mps_batch = _round_pow2(max(8.0, system_ram_gb * 4.8), lo=8)
        return HardwarePlan(
            device="mps",
            batch_size=mps_batch,
            num_workers=num_workers,
            training_cap=max(4, target_per_trial_epochs),
            label="GPU: Apple Metal",
        )

    # CPU: batch_size scales with core count (~2 samples/core), uncapped.
    cpu_batch = _round_pow2(max(8.0, cpu_count * 2.0), lo=8)
    return HardwarePlan(
        device="cpu",
        batch_size=cpu_batch,
        num_workers=num_workers,
        training_cap=max(4, target_per_trial_epochs),
        label=f"CPU only ({cpu_count} logical cores)",
    )


def _slugify(value: str) -> str:
    slug = "".join(character.lower() if character.isalnum() else "-" for character in value.strip())
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-") or "profile"


def _profile_root(project_root: Path) -> Path:
    return ensure_dir(project_root / "profiles")


def _profile_dir(project_root: Path, name: str) -> Path:
    return ensure_dir(_profile_root(project_root) / _slugify(name))


def _profile_paths(project_root: Path, name: str) -> dict[str, Path]:
    directory = _profile_dir(project_root, name)
    exports_dir = ensure_dir(directory / "exports")
    return {
        "dir": directory,
        "profile": directory / "profile.json",
        "summary": directory / "summary.json",
        "trials": directory / "trials.json",
        "predictions": directory / "predictions.json",
        "events": directory / "events.jsonl",
        "profile_log": directory / "profile_log.jsonl",
        "profile_export": exports_dir / "profile_export_latest.json",
        "configs": ensure_dir(directory / "configs"),
    }


def _settings_from_payload(payload: dict[str, Any]) -> AnalysisSettings:
    allowed = {f.name for f in fields(AnalysisSettings)}
    filtered = {key: value for key, value in dict(payload).items() if key in allowed}
    # Reconstruct FamilyGoal objects from plain dicts (asdict() flattens them on save).
    if "goals" in filtered and isinstance(filtered["goals"], dict):
        goal_fields = {f.name for f in fields(FamilyGoal)}
        filtered["goals"] = {
            family: (
                FamilyGoal(**{k: v for k, v in goal_data.items() if k in goal_fields})
                if isinstance(goal_data, dict)
                else goal_data
            )
            for family, goal_data in filtered["goals"].items()
        }
    settings = AnalysisSettings(**filtered)
    settings.auto_epoch_cap = max(4, int(settings.auto_epoch_cap))
    settings.max_epochs = max(4, int(settings.max_epochs))
    # Accept both the new 'coverage_target' key and the legacy 'target_bucket_hits' key.
    if "coverage_target" not in payload and "target_bucket_hits" in payload:
        settings.coverage_target = max(1, int(payload["target_bucket_hits"]))
    # Only derive max_trials automatically when the caller did not explicitly set one.
    if "max_trials" not in payload:
        settings.max_trials = recommend_max_trials(settings.auto_epoch_cap)
    settings.coverage_target = max(1, int(settings.coverage_target))
    return settings


ADAPTIVE_FACTOR_NAMES: tuple[str, ...] = (
    "dead_wake_threshold",
    "dead_drop_threshold",
    "target_group_size",
    "min_group_size",
    "max_group_size",
    "tightness",
    "attention_weight",
    "max_memberships_per_node",
    "cofire_threshold",
    "merge_threshold",
    "split_threshold",
    "level_fanout",
    "push_weight",
    "pull_weight",
    "usage_weight",
    "dead_usage_weight",
    "cofire_weight",
    "signal_attention_weight",
    "novelty_weight",
    "saturation_weight",
    "redundancy_weight",
    "group_size_weight",
    "idle_usage_pull",
    "idle_attention_pull",
    "node_pull_weight",
    "overlap_pull_weight",
    "exclusivity_weight",
    "class_coherence_weight",
    "ema_decay",
    "node_wake_threshold",
    "promote_threshold",
    "node_retire_threshold",
    "demote_threshold",
    "consensus_checks",
    "promote_threshold_level_decay",
    "idle_pull_min_group_size",
    "base_cost",
    "global_node_exponent",
    "level_node_exponent",
    "group_size_exponent",
    "group_exponent",
    "level_exponent",
    "cooldown_epochs",
    "proposal_limit",
    "accept_loss_increase",
    "accept_accuracy_drop",
    "grow_threshold",
)


FACTOR_SENSITIVITY_PARAMETERS: tuple[SearchParameter, ...] = tuple(
    SearchParameter(
        f"{factor_name}_sensitivity",
        "float",
        ("pop_up_graph",),
        minimum=0.0,
        maximum=1.0,
    )
    for factor_name in ADAPTIVE_FACTOR_NAMES
)


BASE_SEARCH_PARAMETERS: tuple[SearchParameter, ...] = (
    # full_block works well with both optimisers; pop_up_graph uses adamw only.
    # 33-trial evidence: SGD collapses 42 % of pop_up_graph runs vs 15 % for AdamW.
    # The dynamic grow/drop/merge logic conflicts with SGD's momentum accumulation,
    # so SGD is removed from the pop_up_graph search space to stop wasting budget
    # on a known-dead region.  full_block keeps both choices for full characterisation.
    SearchParameter("optimizer", "choice", ("full_block",), choices=("adamw", "sgd")),
    SearchParameter("optimizer", "choice", ("pop_up_graph",), choices=("adamw",)),
    SearchParameter(
        "learning_rate", "float", MODEL_FAMILIES, minimum=1e-4, maximum=5e-3, log_scale=True
    ),
    SearchParameter(
        "min_learning_rate", "float", MODEL_FAMILIES, minimum=1e-7, maximum=1e-4, log_scale=True
    ),
    SearchParameter(
        "weight_decay", "float", MODEL_FAMILIES, minimum=1e-5, maximum=5e-3, log_scale=True
    ),
    SearchParameter("scheduler", "choice", MODEL_FAMILIES, choices=("cosine", "none")),
    SearchParameter("dropout", "float", MODEL_FAMILIES, minimum=0.0, maximum=0.35),
    SearchParameter("label_smoothing", "float", MODEL_FAMILIES, minimum=0.0, maximum=0.1),
    # width_scale as a continuous float: the model width is naturally a real multiplier.
    SearchParameter("width_scale", "float", MODEL_FAMILIES, minimum=0.5, maximum=2.0),
    SearchParameter("stage_blocks_0", "int", MODEL_FAMILIES, minimum=1, maximum=4),
    SearchParameter("stage_blocks_1", "int", MODEL_FAMILIES, minimum=1, maximum=4),
    SearchParameter("stage_blocks_2", "int", MODEL_FAMILIES, minimum=1, maximum=4),
    SearchParameter("initial_active_ratio", "float", ("pop_up_graph",), minimum=0.15, maximum=0.75),
    # dead_wake_threshold: sentinel activity above this → add a new node to the group.
    # dead_drop_threshold: active node drops below this → becomes new sentinel, old retired.
    SearchParameter("dead_wake_threshold", "float", ("pop_up_graph",), minimum=0.0, maximum=1.0),
    SearchParameter("dead_drop_threshold", "float", ("pop_up_graph",), minimum=0.01, maximum=0.5),
    SearchParameter("target_group_size", "int", ("pop_up_graph",), minimum=2, maximum=24),
    SearchParameter("min_group_size", "int", ("pop_up_graph",), minimum=1, maximum=12),
    SearchParameter("max_group_size", "int", ("pop_up_graph",), minimum=8, maximum=64),
    SearchParameter("tightness", "float", ("pop_up_graph",), minimum=0.25, maximum=0.9),
    SearchParameter("attention_weight", "float", ("pop_up_graph",), minimum=0.1, maximum=0.95),
    SearchParameter("max_memberships_per_node", "int", ("pop_up_graph",), minimum=1, maximum=6),
    SearchParameter("cofire_threshold", "float", ("pop_up_graph",), minimum=0.2, maximum=0.85),
    SearchParameter("merge_threshold", "float", ("pop_up_graph",), minimum=0.5, maximum=0.99),
    SearchParameter("split_threshold", "float", ("pop_up_graph",), minimum=0.05, maximum=0.65),
    SearchParameter("push_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=3.0),
    SearchParameter("pull_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=3.0),
    SearchParameter("usage_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter("dead_usage_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter("cofire_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter(
        "signal_attention_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0
    ),
    SearchParameter("novelty_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter("saturation_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter("redundancy_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter("node_pull_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter("overlap_pull_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    # exclusivity_weight: pull penalty for groups whose nodes are shared with other groups.
    # 0.0 = nodes may be freely shared; higher values push groups toward exclusive node ownership.
    SearchParameter("exclusivity_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    # class_coherence_weight: push bonus for groups strongly aligned with a single output class.
    # Derived from absolute classifier weight columns aggregated per group.
    # 0.0 = disabled; higher values reward class-specialised groups.
    SearchParameter("class_coherence_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter("ema_decay", "float", ("pop_up_graph",), minimum=0.8, maximum=0.99),
    # Idle-pull coefficients — 0.0 means no baseline pull from unused nodes/attention
    # (network can grow freely early), 2.0 means heavy inertia against growth.
    # These span the full range from "almost certain to wake" to "almost never wakes".
    SearchParameter("idle_usage_pull", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter("idle_attention_pull", "float", ("pop_up_graph",), minimum=0.0, maximum=1.5),
    # Thresholds — ranges extend from near-zero (fires with any signal) to far beyond
    # the max achievable net_pressure (effectively never fires), giving full coverage.
    SearchParameter("node_wake_threshold", "float", ("pop_up_graph",), minimum=0.0, maximum=3.0),
    SearchParameter("promote_threshold", "float", ("pop_up_graph",), minimum=0.0, maximum=3.0),
    SearchParameter(
        "node_retire_threshold", "float", ("pop_up_graph",), minimum=-3.0, maximum=-0.0
    ),
    SearchParameter("demote_threshold", "float", ("pop_up_graph",), minimum=-3.0, maximum=-0.0),
    SearchParameter("consensus_checks", "int", ("pop_up_graph",), minimum=1, maximum=4),
    SearchParameter("promote_threshold_level_decay", "float", ("pop_up_graph",), minimum=0.6, maximum=1.0),
    SearchParameter("idle_pull_min_group_size", "int", ("pop_up_graph",), minimum=1, maximum=8),
    SearchParameter("base_cost", "float", ("pop_up_graph",), minimum=0.01, maximum=0.25),
    SearchParameter("global_node_exponent", "float", ("pop_up_graph",), minimum=1.0, maximum=1.35),
    SearchParameter("level_node_exponent", "float", ("pop_up_graph",), minimum=1.0, maximum=1.25),
    SearchParameter("group_size_exponent", "float", ("pop_up_graph",), minimum=1.0, maximum=1.2),
    SearchParameter("group_exponent", "float", ("pop_up_graph",), minimum=1.0, maximum=1.25),
    SearchParameter("level_exponent", "float", ("pop_up_graph",), minimum=1.0, maximum=1.3),
    # soft_node_budget on a log scale; rounded to nearest power of two at config time.
    # Capped at 1024 — the 256-4096 range was pre-allocating thousands of node slots
    # (e.g. node_bank_size=82, max_nodes=1403, max_levels=17 → 96 % wasted pre-alloc).
    # 1024 gives ample capacity while keeping model size and memory under control.
    SearchParameter(
        "soft_node_budget", "int", ("pop_up_graph",), minimum=256, maximum=1024, log_scale=True
    ),
    SearchParameter("cooldown_epochs", "int", ("pop_up_graph",), minimum=0, maximum=1),
    SearchParameter("proposal_limit", "int", ("pop_up_graph",), minimum=1, maximum=6),
    # accept_loss_increase / accept_accuracy_drop: thresholds the QuickValidationGuard uses
    # to reject growth proposals when the model is already generalising poorly.
    # 0.0 = gate is fully closed (any gap blocks growth), high = gate is wide open.
    SearchParameter("accept_loss_increase", "float", ("pop_up_graph",), minimum=0.0, maximum=0.5),
    SearchParameter("accept_accuracy_drop", "float", ("pop_up_graph",), minimum=0.0, maximum=0.3),
    SearchParameter("group_size_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=1.5),
    SearchParameter(
        "push_node_strategy", "choice", ("pop_up_graph",), choices=("first_member", "highest_usage")
    ),
    SearchParameter(
        "connectivity_mode",
        "choice",
        ("pop_up_graph",),
        choices=("previous_groups_only", "level_fanout"),
    ),
    SearchParameter("level_fanout", "int", ("pop_up_graph",), minimum=1, maximum=6),
    SearchParameter("grow_threshold", "float", ("pop_up_graph",), minimum=0.3, maximum=1.0),
    SearchParameter(
        "factor_adaptation_rate",
        "float",
        ("pop_up_graph",),
        minimum=0.0,
        maximum=0.2,
    ),
    SearchParameter(
        "factor_adaptation_max_adjustment",
        "float",
        ("pop_up_graph",),
        minimum=0.0,
        maximum=0.75,
    ),
    *FACTOR_SENSITIVITY_PARAMETERS,
    # ---------------------------------------------------------------------------
    # Augmentation parameters — apply to all model families.
    # 0.0 / False means the augmentation is disabled for that trial.
    # The sampler explores whether each augmentation helps a given architecture.
    # ---------------------------------------------------------------------------
    SearchParameter("augment_rotation_deg", "float", MODEL_FAMILIES, minimum=0.0, maximum=30.0),
    SearchParameter("augment_color_jitter", "float", MODEL_FAMILIES, minimum=0.0, maximum=0.5),
    SearchParameter("augment_vflip", "choice", MODEL_FAMILIES, choices=(False, True)),
    SearchParameter("augment_cutout_prob", "float", MODEL_FAMILIES, minimum=0.0, maximum=0.5),
)


def _co_dataset_choices() -> tuple[str, ...]:
    """Return all non-empty subsets of DATASETS as comma-joined strings.

    Subsets of size 1 (single-dataset) and up to size 3 (triples) are included.
    Larger subsets are omitted to keep the search space tractable:
    with 5 datasets that gives 5 + 10 + 10 = 25 distinct combinations.
    """
    import itertools

    names = sorted(DATASETS)
    combos: list[str] = []
    for size in range(1, min(4, len(names) + 1)):
        for combo in itertools.combinations(names, size):
            combos.append(",".join(combo))
    return tuple(combos)


# Pre-computed once at import time.
CO_DATASET_CHOICES: tuple[str, ...] = _co_dataset_choices()


def _search_parameters(settings: AnalysisSettings) -> tuple[SearchParameter, ...]:
    # batch_size maximum is hardware-adaptive: the sampler’s range scales with
    # the actual GPU/CPU memory rather than a static constant.
    bs_max = max(8, int(settings.max_batch_size))
    # Architectural ceilings from settings — the user can tighten these to keep
    # models within hardware or experiment-budget limits.
    nbs_max = max(64, int(settings.max_node_bank_size))
    lvl_max = max(1, int(settings.max_levels))
    # co_datasets: each choice is a comma-joined subset of dataset names.
    # Single-dataset choices give single-head training; multi-dataset choices
    # enable co-training with a shared backbone and per-dataset heads.
    # The sampler explores all combinations automatically.
    base: tuple[SearchParameter, ...] = (
        SearchParameter("co_datasets", "choice", MODEL_FAMILIES, choices=CO_DATASET_CHOICES),
        SearchParameter(
            "epochs", "int", MODEL_FAMILIES, minimum=4, maximum=settings.max_epochs, log_scale=True
        ),
        # batch_size on a log scale; max adapts to hardware at settings-creation time.
        SearchParameter(
            "batch_size", "int", MODEL_FAMILIES, minimum=8, maximum=bs_max, log_scale=True
        ),
        # Data-pool dimensions: how much data and how many categories to train on.
        # Both are sampled on a log scale so the low end (data-starved regime) gets
        # denser coverage — that’s where the interesting generalisation behaviour is.
        SearchParameter(
            "data_fraction", "float", MODEL_FAMILIES, minimum=0.05, maximum=1.0, log_scale=True
        ),
        SearchParameter(
            "category_fraction", "float", MODEL_FAMILIES, minimum=0.1, maximum=1.0, log_scale=True
        ),
        # node_bank_size applies to both families: pop_up_graph uses it as a growable bank,
        # full_block uses it as a fixed dense layer width.  Sharing the dimension lets the
        # sweep compare the two at equivalent architectural scales.
        # Upper bound is user-settable via settings.max_node_bank_size.
        SearchParameter(
            "node_bank_size", "int", MODEL_FAMILIES, minimum=64, maximum=nbs_max, log_scale=True
        ),
        # max_levels for full_block only — pop_up_graph derives its level count from the
        # node budget at runtime.  Sweeping depth on the static baseline reveals how much
        # of full_block’s advantage comes from depth vs raw parameter count.
        # Upper bound is user-settable via settings.max_levels.
        SearchParameter("max_levels", "int", ("full_block",), minimum=1, maximum=lvl_max),
        *BASE_SEARCH_PARAMETERS,
    )
    return base


def _sample_epochs_weighted(
    trials: list[dict[str, Any]],
    model_family: str,
    rng: random.Random,
    max_epochs: int = DEFAULT_MAX_EPOCHS,
) -> int:
    """Continuously weighted epoch sampler bounded by max_epochs.

    Draws a candidate on a log scale from 4 to max_epochs.  The probability
    density at any point x is proportional to:

        w(x) = size_prior(x) * sparsity(x)

    where:
        size_prior(x) = 1 / x          -- uniform on log scale; small epochs
                                           are inherently denser in absolute
                                           terms so this keeps them preferred
        sparsity(x)   = exp(-density)  -- repulsion from already-run values;
                                           density is estimated as the sum of
                                           Gaussian kernels (on log scale) from
                                           every past epoch count

    This produces a fill-smallest-first behaviour: the sampler strongly
    prefers short runs and only creeps toward max_epochs once small values
    are saturated by KDE repulsion.
    """
    log_min = math.log10(4.0)
    log_max = math.log10(max(4, max_epochs))
    # Kernel bandwidth on log scale (~0.3 means runs within a 2x factor repel each other).
    bandwidth = 0.3

    past_logs = [
        math.log10(max(int(t.get("params", {}).get("epochs", 0)), 1))
        for t in _completed_trials(trials, model_family)
        if int(t.get("params", {}).get("epochs", 0)) >= 4
    ]

    def weight(log_x: float) -> float:
        # 1/x size prior: each doubling of epoch count is half as likely a-priori.
        # This strongly favours small runs and only allows large ones once the
        # small region has been saturated by KDE repulsion.
        size_prior = 1.0 / (10**log_x)
        if past_logs:
            density = sum(math.exp(-0.5 * ((log_x - lp) / bandwidth) ** 2) for lp in past_logs)
        else:
            density = 0.0
        sparsity = math.exp(-density)
        return size_prior * sparsity

    # w_max estimated over [log_min, log_max] — the actual search range.
    grid = [log_min + (log_max - log_min) * i / 300 for i in range(301)]
    w_max = max(weight(lx) for lx in grid)

    for _ in range(2048):
        # expovariate(3.0) on log scale: mean step = 1/3 decade (~2x in linear).
        # Combined with 1/x prior this produces very strong small-epoch preference
        # while creeping toward max_epochs as small values become saturated.
        log_x = log_min + rng.expovariate(3.0)
        if log_x > log_max:
            continue  # reject out-of-range candidates
        w = weight(log_x)
        if rng.random() < w / w_max:
            return max(4, min(int(round(10**log_x)), max_epochs))

    # Fallback: sample log-uniformly over [4, max_epochs].
    return max(4, min(int(round(10 ** rng.uniform(log_min, log_max))), max_epochs))


def _parameters_for_model(settings: AnalysisSettings, model_family: str) -> list[SearchParameter]:
    return [
        parameter
        for parameter in _search_parameters(settings)
        if parameter.applies_to(model_family)
    ]


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    import time as _time

    for _attempt in range(6):
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            # Transient decode error: file may be mid-rename on Windows/OneDrive.
            # Allow a couple of short retries before giving up.
            if _attempt >= 2:
                return default
            _time.sleep(0.05 + random.uniform(0, 0.05))
        except PermissionError:
            if _attempt == 5:
                return default
            _time.sleep(0.15 * (2**_attempt) + random.uniform(0, 0.05))
    return default


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Atomic write: serialise to a sibling .tmp file then rename over the target.
    # This prevents partial reads if two processes (GUI + headless) write concurrently,
    # and also prevents OneDrive sync locks from leaving a truncated file behind.
    tmp = path.with_suffix(".tmp")
    text = json.dumps(payload, indent=2)
    for _attempt in range(6):
        try:
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, path)
            return
        except PermissionError:
            import time as _time

            _time.sleep(0.15 * (2**_attempt) + random.uniform(0, 0.05))
    # Final attempt — let it raise if still locked after retries.
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _append_event(project_root: Path, profile_name: str, payload: dict[str, Any]) -> None:
    paths = _profile_paths(project_root, profile_name)
    append_jsonl(paths["events"], {"time": now_iso(), **payload})


def _write_profile_export_bundle(
    project_root: Path,
    profile_name: str,
    profile: dict[str, Any],
    trials: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    paths = _profile_paths(project_root, profile_name)
    settings_payload = dict(profile.get("settings", {}))
    export_payload = {
        "generated_at": now_iso(),
        "profile_name": profile_name,
        "profile": profile,
        "summary": summary,
        "trials": trials,
        "coverage_tables": {
            family: coverage_table_rows_from_payload(settings_payload, trials, family)
            for family in MODEL_FAMILIES
        },
    }
    _write_json(paths["profile_export"], export_payload)


def _fingerprint_run_count(
    trials: list[dict[str, Any]],
    model_family: str,
    fingerprint: str,
) -> int:
    # Only count completed trials — interrupted/failed ones produced no valid results
    # and must not block a fingerprint from being retried.
    return sum(
        1
        for trial in trials
        if (
            trial.get("model_family") == model_family
            and trial.get("fingerprint") == fingerprint
            and trial.get("status") == "completed"
        )
    )


def _select_repeat_source(
    trials: list[dict[str, Any]],
    model_family: str,
) -> dict[str, Any] | None:
    # Use only completed + running trials for the interval counter so that a
    # large backlog of interrupted trials doesn't distort the repeat cadence.
    active_family_trials = [
        trial
        for trial in trials
        if trial.get("model_family") == model_family
        and trial.get("status") in ("completed", "running")
    ]
    if not active_family_trials or len(active_family_trials) % REPEAT_INTERVAL_PER_FAMILY != 0:
        return None

    completed = [trial for trial in active_family_trials if trial.get("status") == "completed"]
    repeatable = [
        trial
        for trial in completed
        if _fingerprint_run_count(trials, model_family, str(trial.get("fingerprint", "")))
        < TARGET_RUNS_PER_FINGERPRINT
    ]
    if not repeatable:
        return None
    repeatable.sort(key=lambda trial: float(trial.get("score", 0.0)), reverse=True)
    return repeatable[0]


def _read_trials(project_root: Path, profile_name: str) -> list[dict[str, Any]]:
    trials = list(_read_json(_profile_paths(project_root, profile_name)["trials"], []))
    family_counts = {family: 0 for family in MODEL_FAMILIES}
    changed = False
    for trial in trials:
        family = str(trial.get("model_family", ""))
        if family in family_counts:
            family_counts[family] += 1
            if "family_trial_number" not in trial:
                trial["family_trial_number"] = family_counts[family]
                changed = True
            if "model_label" not in trial:
                trial["model_label"] = MODEL_FAMILY_LABELS[family]
                changed = True
        if "batch_size" not in trial:
            params = trial.get("params", {})
            if "batch_size" in params:
                trial["batch_size"] = params["batch_size"]
                changed = True
        if "search_score" not in trial:
            trial["search_score"] = float(trial.get("coverage_score", 0.0))
            changed = True
    if changed:
        _write_json(_profile_paths(project_root, profile_name)["trials"], trials)
    return trials


def _write_trials(project_root: Path, profile_name: str, trials: list[dict[str, Any]]) -> None:
    _write_json(_profile_paths(project_root, profile_name)["trials"], trials)


def _read_profile(project_root: Path, profile_name: str) -> dict[str, Any]:
    return dict(_read_json(_profile_paths(project_root, profile_name)["profile"], {}))


def _write_profile(project_root: Path, profile_name: str, profile: dict[str, Any]) -> None:
    _write_json(_profile_paths(project_root, profile_name)["profile"], profile)


def _with_default_status(
    settings: AnalysisSettings, existing: dict[str, Any] | None = None
) -> dict[str, Any]:
    profile = dict(existing or {})
    profile.setdefault("created_at", now_iso())
    profile["updated_at"] = now_iso()
    profile["settings"] = asdict(settings)
    profile.setdefault("status", "idle")
    profile.setdefault("stop_reason", "")
    return profile


def ensure_analysis_profile(project_root: Path, settings: AnalysisSettings) -> dict[str, Any]:
    profile = _with_default_status(settings, _read_profile(project_root, settings.name))
    _write_profile(project_root, settings.name, profile)
    paths = _profile_paths(project_root, settings.name)
    if not paths["trials"].exists():
        _write_json(paths["trials"], [])
    if not paths["predictions"].exists():
        _write_json(paths["predictions"], [])
    return profile


def load_analysis_profile(project_root: Path, profile_name: str) -> dict[str, Any]:
    paths = _profile_paths(project_root, profile_name)
    profile = dict(_read_json(paths["profile"], {}))
    return {
        "profile": profile,
        "trials": list(_read_json(paths["trials"], [])),
        "predictions": list(_read_json(paths["predictions"], [])),
        "summary": dict(_read_json(paths["summary"], {})),
        "paths": {key: str(value) for key, value in paths.items() if key not in {"dir", "configs"}},
        "profile_dir": str(paths["dir"]),
    }


def list_analysis_profiles(project_root: Path) -> list[dict[str, Any]]:
    """Return a summary of every profile found in the profiles directory.

    Each entry contains the profile name, status, trial count, and key
    settings so the UI can display and select profiles without loading
    full trial data.  Profiles are sorted with active/running ones first,
    then by last-updated descending.
    """
    profiles_root = project_root / "profiles"
    if not profiles_root.exists():
        return []

    results: list[dict[str, Any]] = []
    for child in profiles_root.iterdir():
        if not child.is_dir():
            continue
        profile_file = child / "profile.json"
        trials_file = child / "trials.json"
        if not profile_file.exists():
            continue
        try:
            profile = dict(_read_json(profile_file, {}))
            trials = list(_read_json(trials_file, []))
        except Exception:
            continue

        settings = profile.get("settings", {})
        status = profile.get("status", "unknown")
        completed = sum(1 for t in trials if t.get("status") == "completed")
        results.append({
            "name": child.name,
            "status": status,
            "trial_count": len(trials),
            "completed_count": completed,
            "dataset": settings.get("dataset", ""),
            "objective": settings.get("objective", ""),
            "updated_at": profile.get("updated_at", ""),
            "archived_at": profile.get("archived_at", ""),
            "stop_reason": profile.get("stop_reason", ""),
        })

    # Active/running first, then archived, then by updated_at descending
    _status_order = {"running": 0, "idle": 1, "stopped": 2, "archived": 3, "unknown": 4}
    results.sort(key=lambda p: (_status_order.get(p["status"], 4), p["updated_at"]), reverse=False)
    results.sort(key=lambda p: _status_order.get(p["status"], 4))
    return results


def reset_analysis_profile(
    project_root: Path,
    profile_name: str,
    preserve_model_families: set[str] | None = None,
) -> None:
    """Wipe all trial history for a profile so it can be restarted fresh.

    Clears trials, predictions, events, and summary.  When preserve_model_families
    is provided, completed trials from those families are kept as fixed baselines.
    The profile metadata (dataset, settings) is preserved but its status is reset
    to idle.
    """
    paths = _profile_paths(project_root, profile_name)
    preserve_model_families = preserve_model_families or set()
    all_trials = _read_trials(project_root, profile_name)
    if preserve_model_families:
        preserved_trials = [
            trial
            for trial in all_trials
            if str(trial.get("model_family", "")) in preserve_model_families
            and trial.get("status") == "completed"
        ]
        _write_json(paths["trials"], preserved_trials)
    else:
        preserved_trials = []
        _write_json(paths["trials"], [])
    preserved_trial_ids = {int(trial.get("trial_id", -1)) for trial in preserved_trials}
    removed_trials = [
        trial
        for trial in all_trials
        if int(trial.get("trial_id", -1)) not in preserved_trial_ids
    ]

    def _path_inside(path: Path, root: Path) -> bool:
        try:
            resolved_path = os.path.normcase(str(path.resolve(strict=False)))
            resolved_root = os.path.normcase(str(root.resolve(strict=False)))
            return os.path.commonpath([resolved_path, resolved_root]) == resolved_root
        except (OSError, ValueError):
            return False

    def _force_remove(func: Any, path: str, _exc_info: Any) -> None:
        try:
            os.chmod(path, 0o777)
            func(path)
        except OSError:
            pass

    configs_root = paths["configs"]
    preserved_configs = {
        Path(str(trial.get("config_path", ""))).resolve(strict=False)
        for trial in preserved_trials
        if trial.get("config_path")
    }
    if configs_root.exists():
        for config_path in configs_root.glob("*.toml"):
            resolved_config = config_path.resolve(strict=False)
            if resolved_config in preserved_configs:
                continue
            if _path_inside(resolved_config, configs_root):
                try:
                    config_path.unlink()
                except FileNotFoundError:
                    pass

    profile = _read_profile(project_root, profile_name)
    settings_payload = dict(profile.get("settings", {})) if profile else {}
    runs_root = Path(settings_payload.get("runs_root") or (project_root / "runs"))
    if not runs_root.is_absolute():
        runs_root = project_root / runs_root
    preserved_run_dirs = {
        Path(str(trial.get("run_dir", ""))).resolve(strict=False)
        for trial in preserved_trials
        if trial.get("run_dir")
    }
    removed_run_dirs = {
        Path(str(trial.get("run_dir", ""))).resolve(strict=False)
        for trial in removed_trials
        if trial.get("run_dir")
    }
    for run_dir in removed_run_dirs:
        if run_dir.exists() and _path_inside(run_dir, runs_root):
            shutil.rmtree(run_dir, onerror=_force_remove)
    if runs_root.exists():
        removed_families = {
            str(trial.get("model_family", ""))
            for trial in removed_trials
            if trial.get("model_family")
        }
        for run_dir in runs_root.iterdir():
            if not run_dir.is_dir():
                continue
            resolved_run = run_dir.resolve(strict=False)
            if resolved_run in preserved_run_dirs:
                continue
            run_name = run_dir.name
            if profile_name in run_name and any(family in run_name for family in removed_families):
                if _path_inside(resolved_run, runs_root):
                    shutil.rmtree(resolved_run, onerror=_force_remove)

    _write_json(paths["predictions"], [])
    _write_json(paths["summary"], {})
    if paths["events"].exists():
        paths["events"].write_text("", encoding="utf-8")
    if paths["profile_log"].exists():
        paths["profile_log"].write_text("", encoding="utf-8")
    if profile:
        profile["status"] = "idle"
        profile["stop_reason"] = ""
        profile["updated_at"] = now_iso()
        _write_profile(project_root, profile_name, profile)
    if preserve_model_families:
        refresh_analysis_summary(project_root, profile_name)


def start_analysis_profile(project_root: Path, settings: AnalysisSettings) -> dict[str, Any]:
    profile = ensure_analysis_profile(project_root, settings)
    profile["status"] = "running"
    profile["stop_reason"] = ""
    _write_profile(project_root, settings.name, profile)
    _append_event(project_root, settings.name, {"type": "profile_started"})
    return profile


def stop_analysis_profile(project_root: Path, profile_name: str, reason: str) -> dict[str, Any]:
    profile = _read_profile(project_root, profile_name)
    if not profile:
        return {}
    profile["status"] = "stopped"
    profile["stop_reason"] = reason
    profile["updated_at"] = now_iso()
    _write_profile(project_root, profile_name, profile)
    if reason in {"closed", "interrupted", "stopped_by_user"}:
        trials = _read_trials(project_root, profile_name)
        changed = False
        completed_at = now_iso()
        interrupted_count = 0
        for trial in trials:
            if trial.get("status") == "running":
                trial["status"] = "interrupted"
                trial["completed_at"] = completed_at
                trial["failure_reason"] = reason
                changed = True
                interrupted_count += 1
        if changed:
            _write_trials(project_root, profile_name, trials)
            _append_event(
                project_root,
                profile_name,
                {
                    "type": "running_trials_marked_interrupted",
                    "reason": reason,
                    "count": interrupted_count,
                },
            )
            refresh_analysis_summary(project_root, profile_name)
    _append_event(project_root, profile_name, {"type": "profile_stopped", "reason": reason})
    return profile


def _sample_parameter(parameter: SearchParameter, rng: random.Random) -> Any:
    if parameter.kind == "choice":
        return rng.choice(list(parameter.choices))
    assert parameter.minimum is not None and parameter.maximum is not None
    if parameter.kind == "int":
        if parameter.log_scale:
            low = math.log10(max(float(parameter.minimum), 1.0))
            high = math.log10(max(float(parameter.maximum), 1.0))
            return max(
                int(parameter.minimum),
                min(int(parameter.maximum), int(round(10 ** rng.uniform(low, high)))),
            )
        return rng.randint(int(parameter.minimum), int(parameter.maximum))
    if parameter.log_scale:
        low = math.log10(parameter.minimum)
        high = math.log10(parameter.maximum)
        return 10 ** rng.uniform(low, high)
    return rng.uniform(parameter.minimum, parameter.maximum)


def _trial_health_weight(trial: dict[str, Any]) -> float:
    """KDE sampling weight for a completed trial: range [0.05, 1.0].

    Collapsed trials (active_groups <= 1 after meaningful training) get a
    near-zero weight so their parameter region barely influences the learned
    distribution — the sampler won't be attracted toward configs that merged
    everything into one group.

    Healthy trials are weighted by quality_score so the KDE concentrates on
    regions where smooth-line growth trajectories were observed:
        quality = 0  → weight 0.25  (explored but not great)
        quality = 1  → weight 1.00  (smooth-line region — strong attractor)
    """
    epochs_run = int(trial.get("epochs_run") or 0)
    active_groups = int(trial.get("active_groups") or 2)
    # Continuous collapse penalty: rises as groups fall toward 1 and persists
    # over time — no hard binary switch.
    target_groups = max(2, active_groups)
    _collapse_fraction = max(0.0, 1.0 - (active_groups - 1) / max(target_groups - 1, 1))
    _time_weight = min(1.0, epochs_run / 10.0)
    collapse_penalty = _collapse_fraction * _time_weight
    quality = max(0.0, min(1.0, float(trial.get("quality_score") or 0.0)))
    return max(0.05, (0.25 + 0.75 * quality) * (1.0 - 0.95 * collapse_penalty))


def _past_values_by_param(
    trials: list[dict[str, Any]],
    model_family: str,
) -> dict[str, list[Any]]:
    """Collect all completed-trial parameter values grouped by parameter name."""
    result: dict[str, list[Any]] = {}
    for trial in _completed_trials(trials, model_family):
        for name, value in dict(trial.get("params", {})).items():
            result.setdefault(name, []).append(value)
    return result


# --- Temperature field radiation parameters ---

# How far each trial's vacuum density radiates into surrounding space.
# Each completed trial "claims" the region around it as explored — the kernel
# radius determines how far that claim extends.  0.15 means a trial at the
# centre of the normalised axis influences roughly ±15% of the axis before
# its contribution drops below exp(-0.5) ≈ 0.6.
_VACUUM_BANDWIDTH = 0.15

# How far each trial's performance temperature radiates as a prediction.
# Wider than the vacuum bandwidth so that temperature hints reach into the
# vacuum ahead of full characterisation: the sampler gets a warm/cold signal
# in unexplored space before enough trials have landed to make the vacuum
# density there meaningful.
_PERF_BANDWIDTH = 0.22

# Controls how strongly performance temperature biases exploration direction
# within the vacuum.  0 = pure vacuum density targeting; 1 = strong directional
# pull toward the hot pole.  0.3 gives a gentle warm-edge preference.
_PERF_TEMP_ALPHA = 0.3


def _temperature_fields_by_param(
    trials: list[dict[str, Any]],
    model_family: str,
    objective: str = "balanced",
) -> tuple[dict[str, list[float]], dict[str, list[float]]]:
    """Return (perf_by_param, vacuum_by_param) — two parallel weight fields.

    **Performance temperature** (perf_by_param):
        Each trial is mapped to a bipolar scalar in [-1, +1]:
            temperature = 2 * objective_score - 1
        +1 is the hot pole (best possible result).
        -1 is the cold pole (worst possible result).
        The KDE of these values gives the continuous temperature surface
        across every dimension of the search space.

    **Vacuum density** (vacuum_by_param):
        Every completed trial contributes 1.0 regardless of score.
        The KDE of these values measures how well-explored each region is.
        Low vacuum density = unknown territory = highest sampling priority.
        High vacuum density = the performance temperature reading there
        is trustworthy — the region is characterised to sufficient certainty.

    Together: the sampler targets the vacuum (unknown regions), with a gentle
    directional bias toward the warm edge of the vacuum rather than the cold
    edge.  Once vacuum density is high enough, the performance temperature at
    that location is a reliable guide, not a guess.
    """
    perf: dict[str, list[float]] = {}
    vacuum: dict[str, list[float]] = {}
    for trial in _completed_trials(trials, model_family):
        score = objective_score(trial, objective)
        temp = 2.0 * score - 1.0  # [0, 1] → [-1, +1]
        for name in dict(trial.get("params", {})):
            perf.setdefault(name, []).append(temp)
            vacuum.setdefault(name, []).append(1.0)
    return perf, vacuum


def _kde_sparsity(
    parameter: SearchParameter,
    value: Any,
    past_values: list[Any],
    bandwidth: float = 0.15,
) -> float:
    """Smooth sparsity score in (0, 1].

    Returns 1.0 for a completely unvisited region, approaching 0 as the density
    of nearby past trials increases.  Uses a Gaussian kernel on the normalised
    (log or linear) parameter axis — no hard bucket boundaries.
    """
    if not past_values:
        return 1.0
    if parameter.kind == "choice":
        count = sum(1 for v in past_values if v == value)
        return 1.0 / (1.0 + count)

    low, high = _effective_min_max(parameter)
    if parameter.log_scale:
        log_low = math.log10(max(low, 1e-9))
        log_high = math.log10(max(high, log_low + 1e-9))
        span = max(log_high - log_low, 1e-9)
        norm_val = (math.log10(max(float(value), 1e-9)) - log_low) / span
        norm_past = [(math.log10(max(float(v), 1e-9)) - log_low) / span for v in past_values]
    else:
        span = max(high - low, 1e-9)
        norm_val = (float(value) - low) / span
        norm_past = [(float(v) - low) / span for v in past_values]
    density = sum(math.exp(-0.5 * ((norm_val - p) / bandwidth) ** 2) for p in norm_past)
    return math.exp(-density)


def _sample_parameter_kde(
    parameter: SearchParameter,
    past_values: list[Any],
    rng: random.Random,
    perf_weights: list[float] | None = None,
    vacuum_weights: list[float] | None = None,
) -> Any:
    """Sample using a two-field temperature overlay with independent radiation radii.

    Both fields radiate outward from each trial point via a Gaussian kernel,
    providing a continuous prediction across all of parameter space — not just
    at observed trial locations.

    **Vacuum density field** (vacuum_weights, default 1.0 per trial):
        Radiates with _VACUUM_BANDWIDTH.  Measures how well-explored each
        region is.  exp(-vacuum) is the primary acceptance signal: the sampler
        always targets the lowest-density (most unknown) region first.
        Once vacuum density is high enough in a region the temperature reading
        there is trustworthy — certainty grows with density.

    **Performance temperature field** (perf_weights, bipolar [-1, +1]):
        Radiates with _PERF_BANDWIDTH (wider than vacuum).  Provides a
        Nadaraya-Watson temperature prediction that reaches into the vacuum
        ahead of full characterisation — a warm/cold hint at the edge of the
        known before the vacuum density has caught up.
        Applied as a gentle directional multiplier within the vacuum:
            acceptance *= (1 + ALPHA * max(0, perf_temp))
        This biases exploration toward the warm edge of the vacuum boundary
        without overriding the vacuum priority.

    The wider temperature bandwidth means: when a trial cluster is hot (+1),
    the warm prediction bleeds slightly further into surrounding unexplored
    space than the vacuum density does, so the sampler sees a warm glow at
    the frontier and prefers to explore that direction first.
    Falls back to a uniform draw if acceptance never triggers.
    """
    n = len(past_values)
    _perf_w = perf_weights if perf_weights is not None else [0.0] * n
    _vac_w  = vacuum_weights if vacuum_weights is not None else [1.0] * n

    if parameter.kind == "choice":
        # Choice parameters have no continuous axis so both fields collapse to
        # per-choice counts.  Vacuum: visit count.  Temperature: weighted sum
        # (both using all observations — no kernel, so bandwidth doesn't apply).
        choices = list(parameter.choices)
        vac_counts: dict[Any, float] = {}
        perf_counts: dict[Any, float] = {}
        for v, vw, pw in zip(past_values, _vac_w, _perf_w):
            vac_counts[v]  = vac_counts.get(v, 0.0)  + vw
            perf_counts[v] = perf_counts.get(v, 0.0) + pw
        choice_weights: list[float] = []
        for c in choices:
            vac = vac_counts.get(c, 0.0)
            pt = perf_counts.get(c, 0.0) / max(vac, 1e-9) if vac > 0 else 0.0
            w = (1.0 / (1.0 + vac)) * (1.0 + _PERF_TEMP_ALPHA * max(0.0, pt))
            choice_weights.append(w)
        total = sum(choice_weights)
        r = rng.random() * total
        for c, cw in zip(choices, choice_weights, strict=True):
            r -= cw
            if r <= 0:
                return c
        return choices[-1]

    assert parameter.minimum is not None and parameter.maximum is not None
    use_log = parameter.log_scale
    low, high = float(parameter.minimum), float(parameter.maximum)

    if use_log:
        log_low = math.log10(max(low, 1e-9))
        log_high = math.log10(max(high, 1e-9))
        norm_past = [
            (math.log10(max(float(v), 1e-9)) - log_low) / max(log_high - log_low, 1e-9)
            for v in past_values
        ]
    else:
        span = max(high - low, 1e-9)
        norm_past = [(float(v) - low) / span for v in past_values]

    def _w(t: float) -> float:
        if not norm_past:
            return 1.0
        # Vacuum field: each trial radiates exploration density at _VACUUM_BANDWIDTH.
        vac = sum(
            vw * math.exp(-0.5 * ((t - p) / _VACUUM_BANDWIDTH) ** 2)
            for p, vw in zip(norm_past, _vac_w)
        )
        # Temperature field: each trial radiates its bipolar temperature at
        # _PERF_BANDWIDTH (wider), predicting into unexplored space ahead of vacuum.
        perf_d = sum(
            pw * math.exp(-0.5 * ((t - p) / _PERF_BANDWIDTH) ** 2)
            for p, pw in zip(norm_past, _perf_w)
        )
        # Normalise to get the Nadaraya-Watson temperature estimate at t.
        # Use the wider perf kernel's own density as denominator so the estimate
        # is well-defined even where vacuum density is still near zero.
        perf_norm = sum(
            math.exp(-0.5 * ((t - p) / _PERF_BANDWIDTH) ** 2)
            for p in norm_past
        )
        perf_temp = perf_d / max(perf_norm, 1e-9)
        # Primary: target the vacuum.  Secondary: warm-edge bias within it.
        return math.exp(-vac) * (1.0 + _PERF_TEMP_ALPHA * max(0.0, perf_temp))

    grid = [i / 200 for i in range(201)]
    w_max = max(_w(t) for t in grid)

    for _ in range(512):
        t = rng.random()
        if rng.random() < _w(t) / max(w_max, 1e-9):
            if use_log:
                val = 10 ** (log_low + (log_high - log_low) * t)
            else:
                val = low + (high - low) * t
            return int(round(val)) if parameter.kind == "int" else val
    return _sample_parameter(parameter, rng)


_EPOCHS_DISPLAY_MIN = 4
_EPOCHS_DISPLAY_MAX = 100_000  # upper bound for coverage table display only


def _effective_min_max(parameter: SearchParameter) -> tuple[float, float]:
    """Return (minimum, maximum) for display/coverage, substituting defaults for epochs."""
    lo = float(parameter.minimum or 1)
    hi = (
        float(parameter.maximum)
        if parameter.maximum is not None
        else (float(_EPOCHS_DISPLAY_MAX) if parameter.name == "epochs" else lo + 1)
    )
    return lo, hi


def _normalize_param_value(parameter: SearchParameter, value: Any) -> float:
    """Map any parameter value to the normalised [0, 1] axis used for KDE coverage."""
    if parameter.kind == "choice":
        choices = list(parameter.choices)
        idx = choices.index(value) if value in choices else 0
        return idx / max(len(choices) - 1, 1)
    lo, hi = _effective_min_max(parameter)
    v = float(value)
    if parameter.log_scale or parameter.name == "epochs":
        lo_l = math.log10(max(lo, 1e-9))
        hi_l = math.log10(max(hi, lo + 1e-9))
        v_l = math.log10(max(v, 1e-9))
        return min(max((v_l - lo_l) / max(hi_l - lo_l, 1e-9), 0.0), 1.0)
    return min(max((v - lo) / max(hi - lo, 1e-9), 0.0), 1.0)


def _param_value_at_normalized(parameter: SearchParameter, pos: float) -> str:
    """Convert a normalised [0, 1] position back to a human-readable label."""
    if parameter.kind == "choice":
        choices = list(parameter.choices)
        idx = int(round(pos * (len(choices) - 1)))
        return str(choices[min(max(idx, 0), len(choices) - 1)])
    lo, hi = _effective_min_max(parameter)
    if parameter.log_scale or parameter.name == "epochs":
        lo_l = math.log10(max(lo, 1e-9))
        hi_l = math.log10(max(hi, lo + 1e-9))
        v = 10 ** (lo_l + pos * (hi_l - lo_l))
    else:
        v = lo + pos * (hi - lo)
    if parameter.kind == "int":
        return str(int(round(v)))
    if abs(v) < 0.01 or abs(v) >= 10_000:
        return f"{v:.2e}"
    return f"{v:.3f}"


def _fingerprint_from_parameters(
    model_family: str,
    params: dict[str, Any],
    parameters: list[SearchParameter] | tuple[SearchParameter, ...],
) -> str:
    pieces = [model_family]
    for parameter in parameters:
        value = params[parameter.name]
        if isinstance(value, float):
            pieces.append(f"{parameter.name}={value:.6f}")
        else:
            pieces.append(f"{parameter.name}={value}")
    return "|".join(pieces)


def _fingerprint(settings: AnalysisSettings, model_family: str, params: dict[str, Any]) -> str:
    return _fingerprint_from_parameters(
        model_family,
        params,
        _parameters_for_model(settings, model_family),
    )


def _completed_trials(
    trials: list[dict[str, Any]], model_family: str | None = None
) -> list[dict[str, Any]]:
    filtered = [trial for trial in trials if trial.get("status") == "completed"]
    if model_family is not None:
        filtered = [trial for trial in filtered if trial.get("model_family") == model_family]
    return filtered


def _best_checkpoint_for_family(
    trials: list[dict[str, Any]],
    model_family: str,
    project_root: Path,
) -> Path | None:
    """Return the best.pt path from the highest-scoring completed trial of this family."""
    completed = _completed_trials(trials, model_family)
    if not completed:
        return None

    # Use best_val_accuracy as the scoring key; fall back to test_accuracy.
    def score(trial: dict[str, Any]) -> float:
        return float(trial.get("best_val_accuracy") or trial.get("test_accuracy") or 0.0)

    best_trial = max(completed, key=score)
    run_dir = str(best_trial.get("run_dir", ""))
    if not run_dir:
        return None
    # run_dir may be absolute or relative to project_root.
    candidate = Path(run_dir) if Path(run_dir).is_absolute() else project_root / run_dir
    checkpoint = candidate / "checkpoints" / "best.pt"
    return checkpoint if checkpoint.exists() else None


def _prune_family_checkpoints(
    trials: list[dict[str, Any]],
    model_family: str,
    project_root: Path,
) -> None:
    """Delete checkpoints from every completed trial except the current best-scoring one.

    At analysis scale (100k+ trials) checkpoints accumulate rapidly (~23 MB each).
    We only need the best checkpoint per family for warm-starting repeat trials.
    All others are safe to delete once the trial result is recorded.
    """
    completed = _completed_trials(trials, model_family)
    if len(completed) < 2:
        return  # nothing to prune yet

    def _score(trial: dict[str, Any]) -> float:
        return float(trial.get("best_val_accuracy") or trial.get("test_accuracy") or 0.0)

    best_trial = max(completed, key=_score)
    best_run_dir = str(best_trial.get("run_dir", ""))

    for trial in completed:
        run_dir_str = str(trial.get("run_dir", ""))
        if not run_dir_str or run_dir_str == best_run_dir:
            continue
        candidate = (
            Path(run_dir_str) if Path(run_dir_str).is_absolute() else project_root / run_dir_str
        )
        ckpt = candidate / "checkpoints" / "best.pt"
        if ckpt.exists():
            try:
                ckpt.unlink()
            except OSError:
                pass  # already gone or locked — not fatal


def _runs_disk_bytes(project_root: Path) -> int:
    """Fast estimate of total disk usage under runs/."""
    runs_root = project_root / "runs"
    if not runs_root.exists():
        return 0
    total = 0
    for entry in runs_root.rglob("*"):
        if entry.is_file():
            try:
                total += entry.stat().st_size
            except OSError:
                pass
    return total


def _archive_run_directory(trial: dict[str, Any], project_root: Path) -> bool:
    """Distil a completed run directory into its trial record, then delete the directory.

    Extracts the full epoch curve (accuracy + loss per epoch) and the structural
    edit timeline into compact lists stored on the trial dict.  All other files
    (metrics.jsonl, events.jsonl, config.toml, progress.jsonl, summary.json,
    reports, checkpoints) are deleted, and the directory itself is removed.

    Returns True if the directory was successfully archived and removed.
    """
    run_dir_str = str(trial.get("run_dir", ""))
    if not run_dir_str:
        return False
    run_dir = Path(run_dir_str) if Path(run_dir_str).is_absolute() else project_root / run_dir_str
    if not run_dir.exists():
        return False

    # --- Extract epoch curve from metrics.jsonl ---------------------------------
    metrics_path = run_dir / "metrics.jsonl"
    epoch_curve: list[dict[str, Any]] = []
    if metrics_path.exists():
        for raw in metrics_path.read_text(encoding="utf-8-sig").splitlines():
            raw = raw.strip()
            if not raw:
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError:
                continue
            epoch_curve.append(
                {
                    "e": int(row.get("epoch", 0)),
                    "ta": round(float(row.get("train_accuracy", 0.0)), 4),
                    "va": round(float(row.get("val_accuracy", 0.0)), 4),
                    "tl": round(float(row.get("train_loss", 0.0)), 4),
                    "vl": round(float(row.get("val_loss", 0.0)), 4),
                    "g": int(row.get("grow_events", 0)),
                    "d": int(row.get("drop_events", 0)),
                    "s": int(row.get("split_events", 0)),
                    "m": int(row.get("merge_events", 0)),
                    "p": round(float(row.get("active_nodes", 0)), 0),
                }
            )

    # --- Extract structural edit timeline + signal stats from events.jsonl ------
    events_path = run_dir / "events.jsonl"
    edit_timeline: list[dict[str, Any]] = []
    _archived_suppressed = 0
    _archived_grow_signals = 0
    _archived_prune_signals = 0
    _archived_nursery_graduated = 0
    _archived_nursery_expired = 0
    _archived_reallocations = 0
    _archived_escalations = 0
    if events_path.exists():
        structural_actions = {
            "add_node",
            "push_node",
            "prune_node",
            "pull_node",
            "merge_groups",
            "split_group",
        }
        for raw in events_path.read_text(encoding="utf-8-sig").splitlines():
            raw = raw.strip()
            if not raw:
                continue
            try:
                ev = json.loads(raw)
            except json.JSONDecodeError:
                continue
            ev_type = ev.get("type", "")
            if ev_type in {"edit_applied", "model_rebuilt"} and ev.get("action") in structural_actions:
                edit_timeline.append(
                    {
                        "e": int(ev.get("epoch", 0)),
                        "a": ev.get("action", ""),
                        "g": ev.get("group_id", ""),
                    }
                )
            elif ev_type == "growth_suppressed":
                _archived_suppressed += 1
            elif ev_type == "group_signal":
                _np = float(ev.get("net_pressure", 0.0))
                if _np > 0:
                    _archived_grow_signals += 1
                elif _np < 0:
                    _archived_prune_signals += 1
            elif ev_type == "nursery_graduated":
                _archived_nursery_graduated += 1
            elif ev_type == "nursery_expired":
                _archived_nursery_expired += 1
            elif ev_type == "edit_applied" and ev.get("reallocation_prune"):
                _archived_reallocations += 1
            elif ev_type == "growth_escalated":
                _archived_escalations += 1

    # Compute grow_fraction from archived signals (mirrors what trainer.py reports live).
    _total_sig = max(_archived_grow_signals + _archived_prune_signals, 1)
    _archived_grow_fraction = round(_archived_grow_signals / _total_sig, 4)

    # --- Extract per-epoch grow_fraction peak from metrics.jsonl ----------------
    _peak_grow_fraction = 0.0
    if (run_dir / "metrics.jsonl").exists():
        for _raw in (run_dir / "metrics.jsonl").read_text(encoding="utf-8-sig").splitlines():
            _raw = _raw.strip()
            if not _raw:
                continue
            try:
                _mrow = json.loads(_raw)
            except json.JSONDecodeError:
                continue
            _peak_grow_fraction = max(_peak_grow_fraction, float(_mrow.get("grow_fraction", 0.0)))

    # Store distilled data on the trial record.
    if epoch_curve:
        trial["epoch_curve"] = epoch_curve
    if edit_timeline:
        trial["edit_timeline"] = edit_timeline
    trial["archived"] = True
    trial["archived_suppressed_count"] = _archived_suppressed
    trial["archived_grow_fraction"] = _archived_grow_fraction
    trial["archived_peak_grow_fraction"] = round(_peak_grow_fraction, 4)
    trial["archived_reallocations"] = _archived_reallocations
    trial["archived_escalations"] = _archived_escalations

    # --- Delete the run directory -----------------------------------------------
    import shutil

    try:
        shutil.rmtree(run_dir)
    except OSError:
        return False
    return True


ARCHIVE_KEEP_RECENT_PER_FAMILY = 5  # always keep at least this many recent runs intact


def _maybe_archive_old_runs(
    trials: list[dict[str, Any]],
    profile_name: str,
    project_root: Path,
    threshold_bytes: int,
) -> None:
    """Archive (distil + delete) old run directories when disk usage exceeds threshold.

    Protected runs (never archived):
    - The N most recent completed runs per family.
    - The best-scoring completed run per family.
    - Any run currently marked as running.

    Everything else is eligible for archival, oldest first, until usage drops
    below the threshold.
    """
    if _runs_disk_bytes(project_root) < threshold_bytes:
        return

    completed = [t for t in trials if t.get("status") == "completed" and t.get("run_dir")]
    if not completed:
        return

    # Build protected set: best + N most recent per family.
    protected_dirs: set[str] = set()
    for family in set(t.get("model_family", "") for t in completed):
        family_trials = [
            t for t in completed if t.get("model_family") == family and not t.get("archived")
        ]
        if not family_trials:
            continue
        # Best by score
        best = max(family_trials, key=lambda t: float(t.get("score") or 0.0))
        protected_dirs.add(str(best.get("run_dir", "")))
        # Most recent by trial_id
        recent = sorted(family_trials, key=lambda t: int(t.get("trial_id", 0)), reverse=True)
        for t in recent[:ARCHIVE_KEEP_RECENT_PER_FAMILY]:
            protected_dirs.add(str(t.get("run_dir", "")))

    # Archive oldest unprotected trials first.
    eligible = [
        t
        for t in completed
        if not t.get("archived") and str(t.get("run_dir", "")) not in protected_dirs
    ]
    eligible.sort(key=lambda t: int(t.get("trial_id", 0)))  # oldest first

    for trial in eligible:
        if _runs_disk_bytes(project_root) < threshold_bytes:
            break
        _archive_run_directory(trial, project_root)


# ---------------------------------------------------------------------------
# Continuous KDE coverage — no hard bucket boundaries
# ---------------------------------------------------------------------------

_COVERAGE_BANDWIDTH = 0.15  # Gaussian kernel bandwidth in normalised [0, 1] space
_COVERAGE_GRID_POINTS = 200  # deterministic grid density for 1-D coverage fraction
_COVERAGE_DISPLAY_CELLS = 20  # cells rendered per parameter in the heatmap widget


def _past_normalized_by_param(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
    model_family: str,
) -> dict[str, list[float]]:
    """Build per-parameter lists of normalised (0-1) values from completed trials."""
    past: dict[str, list[float]] = {}
    for trial in _completed_trials(trials, model_family):
        params = trial.get("params", {})
        for parameter in _parameters_for_model(settings, model_family):
            v = params.get(parameter.name)
            if v is not None:
                past.setdefault(parameter.name, []).append(_normalize_param_value(parameter, v))
    return past


def _kde_density_1d(
    norm_values: list[float],
    query: float,
    bandwidth: float = _COVERAGE_BANDWIDTH,
) -> float:
    """Sum of Gaussian kernels at query from a list of normalised past values."""
    if not norm_values:
        return 0.0
    return sum(math.exp(-0.5 * ((query - v) / bandwidth) ** 2) for v in norm_values)


def _coverage_threshold(settings: AnalysisSettings) -> float:
    """KDE density threshold calibrated to coverage_target.

    With N uniformly-distributed trials in [0, 1] and bandwidth h the expected
    density at any interior point ≈ N * h * sqrt(2π) ≈ N * 0.376.  A
    multiplier of 0.5 places the threshold at the ~5th-percentile density when
    N = coverage_target uniform trials have been run, so ~95% of the parameter
    axis is counted as covered at exactly that trial count.  Coverage grows
    smoothly from ~25% of the target (first inflection) to 95% at the target,
    making coverage_target the effective completion count per family.
    """
    return (
        max(1, int(settings.coverage_target)) * _COVERAGE_BANDWIDTH * math.sqrt(2 * math.pi) * 0.5
    )


def _param_coverage_fraction_1d(
    norm_values: list[float],
    coverage_threshold: float,
    bandwidth: float = _COVERAGE_BANDWIDTH,
) -> float:
    """Fraction of the [0, 1] axis where KDE density exceeds coverage_threshold.

    Uses a deterministic equidistant grid (not random MC) so the value is
    stable and never flickers between poll ticks.
    """
    if not norm_values:
        return 0.0
    n = _COVERAGE_GRID_POINTS
    covered = sum(
        1
        for i in range(n)
        if _kde_density_1d(norm_values, (i + 0.5) / n, bandwidth) >= coverage_threshold
    )
    return covered / n


def _win_region_proximity(
    params: dict[str, Any],
    top_trials: list[dict[str, Any]],
    parameters: list[SearchParameter],
    weights: dict[str, float],
    bandwidth: float = 0.25,
) -> float:
    """Importance-weighted proximity to the top-performing trial cluster.

    Returns a score in [0, 1]: how similar is this candidate configuration to
    the confirmed high-scoring trials across all parameter dimensions?  Each
    dimension's contribution is weighted by its importance (|Spearman ρ|) so
    that being near the top trials on critical dimensions (like dataset or LR)
    counts far more than being near them on irrelevant ones (like ema_decay).
    """
    if not top_trials:
        return 0.0
    total_weight = 0.0
    weighted_proximity = 0.0
    for parameter in parameters:
        v = params.get(parameter.name)
        if v is None:
            continue
        top_norms = [
            _normalize_param_value(parameter, t.get("params", {}).get(parameter.name))
            for t in top_trials
            if t.get("params", {}).get(parameter.name) is not None
        ]
        if not top_norms:
            continue
        norm_v = _normalize_param_value(parameter, v)
        density = sum(
            math.exp(-0.5 * ((norm_v - tv) / bandwidth) ** 2) for tv in top_norms
        )
        # Normalise to [0, 1]: max density when candidate sits on top of every top trial.
        proximity = min(density / max(len(top_norms), 1), 1.0)
        w = weights.get(parameter.name, 1.0)
        weighted_proximity += proximity * w
        total_weight += w
    return weighted_proximity / max(total_weight, 1e-9)


def _coverage_score(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
    model_family: str,
    params: dict[str, Any],
    past_by_param: dict[str, list[Any]] | None = None,
    completed: list[dict[str, Any]] | None = None,
    parameters: list[SearchParameter] | None = None,
) -> float:
    if past_by_param is None:
        past_by_param = _past_values_by_param(trials, model_family)
    if completed is None:
        completed = _completed_trials(trials, model_family)
    if parameters is None:
        parameters = _parameters_for_model(settings, model_family)

    # ── Importance weights (used for both sparsity scaling and proximity bonus) ──
    imp_weights = _importance_weights(settings, trials, model_family)

    score = 0.0
    for parameter in parameters:
        if parameter.name not in params:
            continue
        sparsity = _kde_sparsity(
            parameter,
            params[parameter.name],
            past_by_param.get(parameter.name, []),
        )
        # Weight each dimension's sparsity contribution by its importance.
        # Important dimensions must be well-covered; irrelevant ones get a
        # small but non-zero contribution (floor at min_weight = 0.1).
        w = imp_weights.get(parameter.name, 1.0)
        score += sparsity * 2.5 * w

    # Epoch exact-novelty bonus: extra credit when this epoch count is brand new.
    epoch_values = {int(t.get("params", {}).get("epochs", 0)) for t in completed}
    if params.get("epochs") not in epoch_values:
        score += 1.0
    # Smooth epoch density bonus: additional weight toward sparse epoch regions.
    epoch_param = next(
        (p for p in parameters if p.name == "epochs"),
        SearchParameter(
            name="epochs", kind="int", models=(), minimum=4, maximum=settings.max_epochs
        ),
    )
    score += (
        _kde_sparsity(
            epoch_param,
            params.get("epochs", 4),
            past_by_param.get("epochs", []),
            bandwidth=0.15,
        )
        * 3.0
    )

    # ── Win-region proximity bonus ────────────────────────────────────────────
    # Once the sweep has confirmed a high-performing region (≥15 completed
    # trials), add a gentle bonus for candidates that resemble the top-scoring
    # configurations.  This accelerates characterisation of the winning corner
    # without abandoning broad exploration — the sparsity terms above still
    # dominate, so distant-but-sparse regions remain competitive.
    #
    # Confidence ramps from 0 at 15 trials to 1.0 at 50 trials, capping the
    # bonus at 3.0 × proximity (vs sparsity scores of 2.5 × per dimension).
    _MIN_TRIALS_FOR_PROXIMITY = 15
    if len(completed) >= _MIN_TRIALS_FOR_PROXIMITY and imp_weights:
        confidence = min((len(completed) - _MIN_TRIALS_FOR_PROXIMITY) / 35.0, 1.0)
        top_k = max(3, len(completed) // 5)  # top 20%
        top_trials = sorted(
            completed,
            key=lambda t: objective_score(t, settings.objective),
            reverse=True,
        )[:top_k]
        proximity = _win_region_proximity(params, top_trials, parameters, imp_weights)
        score += proximity * confidence * 3.0

    return score


def _importance_weights(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
    model_family: str,
    min_weight: float = 0.1,
) -> dict[str, float]:
    """Per-parameter importance weights derived from Spearman rank correlation with outcome.

    Returns a dict mapping parameter name → weight in [min_weight, 1.0].
    A parameter with |ρ| = 0.8 gets weight 0.8; one with |ρ| = 0.02 gets min_weight.
    Falls back to an empty dict (caller treats missing keys as weight 1.0) when
    fewer than 10 completed trials are available — not enough data for reliable
    correlation estimates.
    """
    completed = _completed_trials(trials, model_family)
    if len(completed) < 10:
        return {}
    importance = param_importance(trials, model_family, settings.objective)
    if not importance:
        return {}
    return {row["parameter"]: max(abs(row["rho"]), min_weight) for row in importance}


def _high_value_coverage_ratio(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
    model_family: str,
    top_fraction: float = 0.25,
) -> float:
    """Coverage of the high-performing region specifically.

    Computes the same importance-weighted 1-D KDE coverage as _coverage_ratio,
    but only counts parameter values from the top-performing trials (top
    top_fraction by objective score).  This answers: 'how densely have we
    explored the winning corner of the space?' — as distinct from overall
    parameter-space coverage.

    Returns 0.0 when there are fewer than 4 completed trials (not enough to
    define a meaningful 'top' slice).
    """
    completed = _completed_trials(trials, model_family)
    if len(completed) < 4:
        return 0.0
    k = max(2, int(len(completed) * top_fraction))
    top_trials = sorted(
        completed, key=lambda t: objective_score(t, settings.objective), reverse=True
    )[:k]

    parameters = _parameters_for_model(settings, model_family)
    if not parameters:
        return 0.0

    # Build normalised value lists from the top trials only.
    top_past: dict[str, list[float]] = {}
    for trial in top_trials:
        params = trial.get("params", {})
        for parameter in parameters:
            v = params.get(parameter.name)
            if v is not None:
                top_past.setdefault(parameter.name, []).append(
                    _normalize_param_value(parameter, v)
                )

    # Use a tighter threshold calibrated to the smaller top-trial count.
    threshold = (
        max(1, k) * _COVERAGE_BANDWIDTH * math.sqrt(2 * math.pi) * 0.5
    )
    weights = _importance_weights(settings, trials, model_family)
    total_weight = 0.0
    weighted_sum = 0.0
    for p in parameters:
        frac = _param_coverage_fraction_1d(top_past.get(p.name, []), threshold)
        w = weights.get(p.name, 1.0)
        weighted_sum += frac * w
        total_weight += w
    return weighted_sum / max(total_weight, 1e-9)


def _coverage_ratio(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
    model_family: str,
) -> float:
    """Importance-weighted 1-D KDE coverage fraction across all parameter dimensions.

    Each parameter axis is normalised to [0, 1].  The fraction covered is
    averaged across dimensions, weighted by each dimension's Spearman rank
    correlation with the objective score.  Dimensions that barely affect
    outcomes (|ρ| ≈ 0) contribute little; dimensions that strongly predict
    outcomes (|ρ| ≈ 0.7+) dominate the aggregate.

    Falls back to an equal-weight mean when fewer than 10 completed trials
    are available for reliable importance estimation.
    """
    parameters = _parameters_for_model(settings, model_family)
    if not parameters:
        return 0.0
    past = _past_normalized_by_param(settings, trials, model_family)
    threshold = _coverage_threshold(settings)
    weights = _importance_weights(settings, trials, model_family)
    total_weight = 0.0
    weighted_sum = 0.0
    for p in parameters:
        frac = _param_coverage_fraction_1d(past.get(p.name, []), threshold)
        w = weights.get(p.name, 1.0)  # equal weight before importance data is available
        weighted_sum += frac * w
        total_weight += w
    return weighted_sum / max(total_weight, 1e-9)


def _coverage_complete(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
) -> tuple[bool, float]:
    """Return (is_complete, overall_fraction) based on KDE density coverage.

    overall_fraction = mean per-dimension KDE coverage fraction across all
    model families and all changeable parameter axes.
    is_complete = every parameter axis of every family has >= 95% of its
    continuous [0, 1] range covered at the target KDE density threshold.
    """
    family_fractions = [_coverage_ratio(settings, trials, f) for f in MODEL_FAMILIES]
    overall = sum(family_fractions) / max(len(family_fractions), 1)
    is_complete = all(f >= 0.95 for f in family_fractions)
    return is_complete, overall


def coverage_table_rows(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
    model_family: str,
) -> list[dict[str, Any]]:
    """Per-parameter continuous KDE density rows for the heatmap display.

    Each parameter is represented by _COVERAGE_DISPLAY_CELLS uniformly-spaced
    probe points along its continuous [0, 1] axis.  'density' holds the KDE
    density at that probe point; 'covered' is True when density >= threshold.
    """
    parameters = _parameters_for_model(settings, model_family)
    past = _past_normalized_by_param(settings, trials, model_family)
    threshold = _coverage_threshold(settings)
    n = _COVERAGE_DISPLAY_CELLS
    rows: list[dict[str, Any]] = []
    for parameter in parameters:
        norm_values = past.get(parameter.name, [])
        for i in range(n):
            q = (i + 0.5) / n
            density = _kde_density_1d(norm_values, q)
            rows.append(
                {
                    "parameter": parameter.name,
                    "cell_index": i,
                    "label": _param_value_at_normalized(parameter, q),
                    "density": round(density, 2),
                    "count": round(density, 2),  # compat alias for heatmap widget
                    "covered": density >= threshold,
                }
            )
    return rows


def coverage_table_rows_from_payload(
    settings_payload: dict[str, Any],
    trials: list[dict[str, Any]],
    model_family: str,
) -> list[dict[str, Any]]:
    settings = _settings_from_payload(settings_payload)
    return coverage_table_rows(settings, trials, model_family)


def objective_score(trial: dict[str, Any], objective: str) -> float:
    """Compute a scalar score for a completed trial under the given objective.

    All objectives produce scores where higher is better.  Raw values are NOT
    directly comparable across different objectives — they are only meaningful
    within a single analysis session for ranking purposes.

    Accuracy is normalised against the dataset's expected ceiling before being
    used in any objective.  This ensures that a strong CIFAR-100 result (e.g.
    75% vs an 82% ceiling) is scored comparably to a strong CIFAR-10 result
    (e.g. 90% vs a 95% ceiling).  Both would yield ≈ 0.92 normalised accuracy.

    Mixed objectives apply soft normalisation so that no single component
    dominates when computing the average:
        speed_norm  — capped at 100 accuracy-points/hour; already acc-proportional
        size_norm   — compactness bonus gated by accuracy (acc × 1/params, capped at acc)
                      so a tiny model only earns compactness credit for what it learned
        eff_norm    — accuracy per million params, capped at acc (not 1.0) so that
                      sub-1M-param models don't get a free efficiency ceiling regardless
                      of how well they performed
    Both size_norm and eff_norm go to zero when accuracy goes to zero, which is the
    correct design: resources only have value when paired with results.
    """
    raw_acc = float(trial.get("best_val_accuracy") or 0.0)
    if raw_acc <= 0.0:
        return 0.0

    # Group collapse penalty: continuous function rising as groups fall toward 1
    # and persisting over time — no hard binary switch.
    _ag = int(trial.get("active_groups") or 2)
    _er = int(trial.get("epochs_run") or 0)
    _target_groups = max(2, _ag)
    _collapse_fraction = max(0.0, 1.0 - (_ag - 1) / max(_target_groups - 1, 1))
    _time_weight = min(1.0, _er / 10.0)
    collapse_penalty = _collapse_fraction * _time_weight
    if collapse_penalty > 0.0:
        return raw_acc * (1.0 - 0.85 * collapse_penalty)

    # Normalise accuracy by dataset difficulty ceiling.
    # For co-trained trials the dataset field is "ds1+ds2+..." — average the ceilings.
    raw_ds = str(trial.get("params", {}).get("co_datasets", "") or trial.get("dataset", ""))
    ds_names = [d.strip() for d in raw_ds.replace("+", ",").split(",") if d.strip() in DATASETS]
    if not ds_names:
        # Legacy single-dataset key
        single = str(trial.get("params", {}).get("dataset", "") or "")
        ds_names = [single] if single in DATASETS else []
    ceiling = (
        sum(DATASETS[d].expected_ceiling for d in ds_names) / len(ds_names) if ds_names else 0.95
    )
    acc = min(raw_acc / max(ceiling, 0.01), 1.0)

    seconds = max(float(trial.get("run_seconds") or 3600.0), 1.0)
    active_params_m = (
        max(
            float(trial.get("active_parameter_count") or trial.get("parameter_count") or 1_000_000),
            1.0,
        )
        / 1_000_000.0
    )

    if objective == "accuracy":
        return acc
    if objective == "efficiency":
        return acc / max(active_params_m, 0.001)
    if objective == "speed":
        return acc / max(seconds / 3600.0, 1e-6)
    if objective == "compact":
        return acc / max(active_params_m**0.5, 0.01)

    # Mixed objectives: soft-normalised average of component scores.
    # speed_norm is already proportional to acc (acc in numerator).
    # size_norm and eff_norm are both gated by acc so that a model with near-zero
    # accuracy never earns compactness or efficiency credit — resources only matter
    # when paired with actual learning.
    speed_norm = min(acc / max(seconds / 3600.0, 1e-6) / 100.0, 1.0)
    size_norm = min(1.0 / max(active_params_m, 0.001), 1.0) * acc
    eff_norm = min(acc / max(active_params_m, 0.001), acc)

    if objective == "accuracy_speed":
        return (acc + speed_norm) / 2.0
    if objective == "accuracy_size":
        return (acc + size_norm) / 2.0
    if objective == "accuracy_efficiency":
        return (acc + eff_norm) / 2.0
    # "balanced" and any unknown objective: all four components equally weighted.
    return (acc + speed_norm + size_norm + eff_norm) / 4.0


def _spearman_rho(xs: list[float], ys: list[float]) -> float:
    """Spearman rank correlation coefficient (Pearson correlation on ranks)."""
    n = len(xs)
    if n < 3:
        return 0.0

    def _ranks(vals: list[float]) -> list[float]:
        """Return fractional (averaged) ranks to handle ties correctly."""
        order = sorted(range(n), key=lambda i: vals[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            # Find the end of this run of equal values.
            while j < n - 1 and vals[order[j]] == vals[order[j + 1]]:
                j += 1
            avg_rank = (i + j) / 2.0 + 1.0  # 1-based average rank
            for k in range(i, j + 1):
                r[order[k]] = avg_rank
            i = j + 1
        return r

    rx, ry = _ranks(xs), _ranks(ys)
    mean_rx = sum(rx) / n
    mean_ry = sum(ry) / n
    num = sum((rx[i] - mean_rx) * (ry[i] - mean_ry) for i in range(n))
    denom = sum((v - mean_rx) ** 2 for v in rx) ** 0.5 * sum((v - mean_ry) ** 2 for v in ry) ** 0.5
    return 0.0 if denom == 0.0 else num / denom


def param_importance(
    trials: list[dict[str, Any]],
    model_family: str,
    objective: str = DEFAULT_OBJECTIVE,
) -> list[dict[str, Any]]:
    """Spearman rank correlation of each hyperparameter with the objective score.

    Returns a list of dicts sorted by |rho| descending:
        {"parameter": str, "rho": float, "n": int}

    Parameters with fewer than 3 distinct values or absent from all trials are
    omitted.  Non-numeric choice parameters (e.g. optimizer) are mapped to
    ordinal indices by sorted unique order.
    """
    completed = [
        t
        for t in trials
        if t.get("model_family") == model_family and t.get("status") == "completed"
    ]
    if len(completed) < 3:
        return []

    scores = [objective_score(t, objective) for t in completed]
    param_names = sorted({k for t in completed for k in t.get("params", {})})
    results: list[dict[str, Any]] = []
    for pname in param_names:
        raw = [t.get("params", {}).get(pname) for t in completed]
        if any(v is None for v in raw):
            continue
        try:
            xs = [float(v) for v in raw]
        except (TypeError, ValueError):
            unique = sorted({str(v) for v in raw})
            if len(unique) < 2:
                continue
            xs = [float(unique.index(str(v))) for v in raw]
        if len({x for x in xs}) < 2:
            continue
        rho = _spearman_rho(xs, scores)
        results.append({"parameter": pname, "rho": round(rho, 4), "n": len(completed)})
    results.sort(key=lambda r: abs(r["rho"]), reverse=True)
    return results


def epoch_coverage_depth(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
    model_family: str,
) -> int:
    """Return the deepest epoch value where KDE density >= the coverage threshold.

    Answers: 'up to what epoch count have we reached target granularity?'
    Returns 0 if no epoch value has reached the threshold yet.
    """
    epoch_param = next((p for p in _search_parameters(settings) if p.name == "epochs"), None)
    if epoch_param is None:
        return 0
    past = _past_normalized_by_param(settings, trials, model_family)
    norm_values = past.get("epochs", [])
    if not norm_values:
        return 0
    threshold = _coverage_threshold(settings)
    deepest = 0
    for i in range(_COVERAGE_GRID_POINTS):
        pos = (i + 0.5) / _COVERAGE_GRID_POINTS
        if _kde_density_1d(norm_values, pos) >= threshold:
            try:
                deepest = max(deepest, int(_param_value_at_normalized(epoch_param, pos)))
            except ValueError:
                pass
    return deepest


def epoch_coverage_depth_from_payload(
    settings_payload: dict[str, Any],
    trials: list[dict[str, Any]],
    model_family: str,
) -> int:
    settings = _settings_from_payload(settings_payload)
    return epoch_coverage_depth(settings, trials, model_family)


def _sample_candidate(
    settings: AnalysisSettings,
    model_family: str,
    rng: random.Random,
    used_fingerprints: set[str],
    trials: list[dict[str, Any]] | None = None,
    *,
    past_by_param: dict[str, list[Any]] | None = None,
    past_perf_by_param: dict[str, list[float]] | None = None,
    past_vacuum_by_param: dict[str, list[float]] | None = None,
    parameters: list[SearchParameter] | None = None,
    completed_count: int | None = None,
    objective: str = "balanced",
) -> dict[str, Any]:
    # Pre-compute past values once per call when history is available.
    if past_by_param is None:
        past_by_param = _past_values_by_param(trials, model_family) if trials is not None else {}
    if past_perf_by_param is None or past_vacuum_by_param is None:
        _perf, _vac = (
            _temperature_fields_by_param(trials, model_family, objective)
            if trials is not None
            else ({}, {})
        )
        if past_perf_by_param is None:
            past_perf_by_param = _perf
        if past_vacuum_by_param is None:
            past_vacuum_by_param = _vac
    if parameters is None:
        parameters = _parameters_for_model(settings, model_family)

    # Low-first epoch bias with no hard cap: inject phantom observations at
    # max_epochs so the KDE treats the high end as already dense, naturally
    # pushing samples toward low values.  Phantom count fades from
    # coverage_target → 0 as real trials accumulate, so the bias dissolves
    # smoothly with no boundary or segment anywhere in the distribution.
    n_completed = (
        completed_count
        if completed_count is not None
        else sum(1 for t in (trials or []) if t.get("status") == "completed")
    )
    n_phantoms = max(0, settings.coverage_target - n_completed)
    if n_phantoms > 0:
        past_by_param = dict(past_by_param)
        past_by_param["epochs"] = (
            list(past_by_param.get("epochs", [])) + [settings.max_epochs] * n_phantoms
        )
        # Phantom epoch observations: temperature = 0.0 (unknown performance),
        # vacuum = 1.0 (they mark the max_epochs region as "explored" enough to
        # push the sampler away from it — that is their entire purpose).
        past_perf_by_param = dict(past_perf_by_param)
        past_perf_by_param["epochs"] = (
            list(past_perf_by_param.get("epochs", [])) + [0.0] * n_phantoms
        )
        past_vacuum_by_param = dict(past_vacuum_by_param)
        past_vacuum_by_param["epochs"] = (
            list(past_vacuum_by_param.get("epochs", [])) + [1.0] * n_phantoms
        )

    for _ in range(512):
        params: dict[str, Any] = {}
        for parameter in parameters:
            if trials is not None and past_by_param:
                params[parameter.name] = _sample_parameter_kde(
                    parameter,
                    past_by_param.get(parameter.name, []),
                    rng,
                    perf_weights=past_perf_by_param.get(parameter.name),
                    vacuum_weights=past_vacuum_by_param.get(parameter.name),
                )
            else:
                params[parameter.name] = _sample_parameter(parameter, rng)
        params["optimizer"] = str(params["optimizer"])
        # batch_size: clamp to a sensible minimum; hardware max applied at config time.
        # No power-of-two snapping — continuous values give better coverage.
        params["batch_size"] = max(1, int(round(float(params["batch_size"]))))
        if model_family == "pop_up_graph":
            params["min_group_size"] = min(
                int(params["min_group_size"]), int(params["target_group_size"])
            )
            params["max_group_size"] = max(
                int(params["max_group_size"]), int(params["target_group_size"])
            )
            params["initial_active_ratio"] = min(
                max(float(params["initial_active_ratio"]), 0.1), 0.9
            )
            # node_bank_size: continuous int, no pow2 snapping.  Minimum of 32 to keep
            # weight matrices meaningful; hardware handles any integer size fine.
            params["node_bank_size"] = max(32, int(round(float(params["node_bank_size"]))))
            params["soft_node_budget"] = max(
                int(params["soft_node_budget"]),
                int(params["node_bank_size"]),
            )
        # Dataset-complexity floor: TinyImageNet is a 200-class 64×64 problem.
        # Trials shorter than this floor don't produce meaningful learning signal
        # for TinyImageNet — the easy co-training heads converge but the hard head
        # hasn't started learning, so the result characterises the easy datasets
        # rather than TinyImageNet.  Clamp up so every TinyImageNet run tells us
        # something real about the architecture's capacity for difficult tasks.
        if "tinyimagenet" in str(params.get("co_datasets", "")):
            params["epochs"] = max(int(params["epochs"]), 20)
        fingerprint = _fingerprint_from_parameters(model_family, params, parameters)
        if fingerprint in used_fingerprints:
            continue
        used_fingerprints.add(fingerprint)
        return params
    raise RuntimeError(f"Unable to sample a fresh candidate for model family '{model_family}'.")


def _candidate_pool(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
    model_family: str,
    rng: random.Random,
    objective: str = "balanced",
) -> list[dict[str, Any]]:
    parameters = _parameters_for_model(settings, model_family)
    past_by_param = _past_values_by_param(trials, model_family)
    past_perf_by_param, past_vacuum_by_param = _temperature_fields_by_param(
        trials, model_family, objective
    )
    completed = _completed_trials(trials, model_family)
    completed_count = sum(
        1 for trial in trials
        if trial.get("status") == "completed" and trial.get("model_family") == model_family
    )
    used_fingerprints = {
        trial["fingerprint"]
        for trial in trials
        if trial.get("model_family") == model_family and "fingerprint" in trial
    }
    candidates: list[dict[str, Any]] = []
    pool_size = 192
    for _ in range(pool_size):
        params = _sample_candidate(
            settings,
            model_family,
            rng,
            used_fingerprints,
            trials,
            past_by_param=past_by_param,
            past_perf_by_param=past_perf_by_param,
            past_vacuum_by_param=past_vacuum_by_param,
            parameters=parameters,
            completed_count=completed_count,
            objective=objective,
        )
        coverage_score = _coverage_score(
            settings,
            trials,
            model_family,
            params,
            past_by_param=past_by_param,
            completed=completed,
            parameters=parameters,
        )
        tie_break = rng.random()
        candidates.append(
            {
                "model_family": model_family,
                "params": params,
                "fingerprint": _fingerprint_from_parameters(model_family, params, parameters),
                "coverage_score": coverage_score,
                "tie_break": tie_break,
            }
        )
    candidates.sort(
        key=lambda candidate: (candidate["coverage_score"], candidate["tie_break"]), reverse=True
    )
    return candidates


def _goal_progress(
    settings: AnalysisSettings,
    trials: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Compute how far each model family is toward its full-layout goal.

    Returns a dict keyed by family name.  Each entry reports the three
    dimensions of completion (volume, coverage, validated configs) individually
    so the GUI and summary can show exactly what is still outstanding.
    """
    progress: dict[str, dict[str, Any]] = {}
    for family in MODEL_FAMILIES:
        raw_goal = settings.goals.get(family)
        goal = raw_goal if isinstance(raw_goal, FamilyGoal) else FamilyGoal()
        completed = _completed_trials(trials, family)
        completed_count = len(completed)
        coverage = _coverage_ratio(settings, trials, family)
        win_coverage = _high_value_coverage_ratio(settings, trials, family)

        # Count fingerprints whose score clears the threshold AND have been
        # independently confirmed at least twice.
        top_fingerprints: dict[str, int] = {}
        for trial in completed:
            score = objective_score(trial, settings.objective)
            if score >= goal.validated_score_threshold:
                fp = str(trial.get("fingerprint", ""))
                if fp:
                    top_fingerprints[fp] = top_fingerprints.get(fp, 0) + 1
        validated_configs = sum(1 for count in top_fingerprints.values() if count >= 2)

        volume_ok = completed_count >= goal.min_completed
        coverage_ok = coverage >= goal.min_coverage
        validated_ok = validated_configs >= goal.min_validated_configs
        progress[family] = {
            "completed": completed_count,
            "min_completed": goal.min_completed,
            "volume_ok": volume_ok,
            "coverage": round(coverage, 4),
            "min_coverage": goal.min_coverage,
            "coverage_ok": coverage_ok,
            # win_coverage: how densely the top-25% of trials cover the winning region.
            # Rises faster than 'coverage' because it focuses only on the high-value corner.
            "win_coverage": round(win_coverage, 4),
            "validated_configs": validated_configs,
            "min_validated_configs": goal.min_validated_configs,
            "validated_ok": validated_ok,
            "complete": volume_ok and coverage_ok and validated_ok,
        }
    return progress


def _choose_next_model(settings: AnalysisSettings, trials: list[dict[str, Any]]) -> str:
    """Choose the model family to run next.

    Priority order:
    1. Families that haven't met BOTH their min_completed AND min_coverage goals
       come before families that have met both.  This ensures a family that has
       enough completed trials but still has uncovered parameter regions (e.g.
       because new search dimensions were added after the first batch of trials)
       continues to receive new trials rather than being locked out while another
       family chases its count goal.
    2. Among needy families, pick the one with lower KDE coverage (least
       explored space).
    3. Trial count breaks remaining ties.
    """
    coverage = {family: _coverage_ratio(settings, trials, family) for family in MODEL_FAMILIES}
    counts = {family: len(_completed_trials(trials, family)) for family in MODEL_FAMILIES}

    def _priority(family: str) -> tuple[int, float, int]:
        raw_goal = settings.goals.get(family)
        goal = raw_goal if isinstance(raw_goal, FamilyGoal) else FamilyGoal()
        # A family is "done" only when it meets both completion and coverage goals.
        # Meeting only one of them still counts as needing more trials.
        above_completed = counts[family] >= goal.min_completed
        above_coverage = coverage[family] >= goal.min_coverage
        fully_done = 1 if (above_completed and above_coverage) else 0
        return (fully_done, coverage[family], counts[family])

    return min(MODEL_FAMILIES, key=_priority)


def _round_width(value: float) -> int:
    return max(8, int(round(value / 8.0) * 8))


def _round_pow2(value: float, lo: int = 1, hi: int = 65536) -> int:
    """Round value to the nearest power of two within [lo, hi]."""
    n = max(1.0, float(value))
    best = 2 ** round(math.log2(n))
    return max(lo, min(best, hi))


def _levels_from_node_budget(node_bank_size: int, max_nodes: int) -> int:
    # Ceiling division: 271 nodes / 158-node bank → 2 levels (158 + 113),
    # not 1.  Floor division was cutting off the last partial level so most
    # trials ended up locked at max_levels=1 with no room to push.
    bank = max(1, int(node_bank_size))
    return max(1, (int(max_nodes) + bank - 1) // bank)


def _apply_parameters_to_config(
    settings: AnalysisSettings, model_family: str, params: dict[str, Any]
) -> ExperimentConfig:
    config = default_config()
    hardware = detect_hardware_plan(settings.auto_epoch_cap)
    width_scale = float(params["width_scale"])
    # Build block layout from three continuous int params (new style) or the
    # legacy "block_layout" string stored in old profile trial records.
    if "stage_blocks_0" in params:
        block_layout = [
            int(params["stage_blocks_0"]),
            int(params["stage_blocks_1"]),
            int(params["stage_blocks_2"]),
        ]
    else:
        block_layout = [int(chunk) for chunk in str(params.get("block_layout", "2,2,2")).split(",")]
    # co_datasets: comma-joined subset string, e.g. "cifar10" or "cifar10,mnist".
    # Single-dataset values map to standard single-head training.
    # Multi-dataset values enable co-training with a shared backbone.
    # Legacy trials may carry a "dataset" key — accept both for compatibility.
    raw_co = params.get("co_datasets") or params.get("dataset", "cifar10")
    co_list = [d.strip() for d in str(raw_co).split(",") if d.strip() in DATASETS]
    if not co_list:
        co_list = ["cifar10"]
    if len(co_list) == 1:
        # Single dataset — standard path.
        config.data.dataset = co_list[0]
        config.data.co_datasets = []
    else:
        # Co-training path.
        config.data.dataset = co_list[0]
        config.data.co_datasets = co_list
    config.data.root = settings.data_root
    # Augmentation — written into DataConfig so build_transforms picks them up.
    config.data.augment_rotation_deg = float(params.get("augment_rotation_deg", 0.0))
    config.data.augment_color_jitter = float(params.get("augment_color_jitter", 0.0))
    config.data.augment_vflip = bool(params.get("augment_vflip", False))
    config.data.augment_cutout_prob = float(params.get("augment_cutout_prob", 0.0))
    # Data-pool dimensions: fraction of training samples and fraction of categories.
    config.data.data_fraction = float(params.get("data_fraction", 1.0))
    config.data.category_fraction = float(params.get("category_fraction", 1.0))
    # batch_size: sampled on a log-continuous int axis; snap to the nearest multiple
    # of 8 so tensors align to CUDA tensor-core boundaries (misaligned sizes leave
    # tensor cores idle and cost ~5-15 % throughput), then clamp to the hardware max.
    _raw_bs = max(8, int(round(float(params.get("batch_size", hardware.batch_size)))))
    sampled_bs = max(8, ((_raw_bs + 4) // 8) * 8)  # round to nearest multiple of 8
    config.data.batch_size = min(sampled_bs, hardware.batch_size)
    config.data.num_workers = hardware.num_workers
    config.output.root = settings.runs_root
    config.train.epochs = max(4, min(int(params["epochs"]), settings.max_epochs))
    # Save every trained epoch so every trial can be resumed or inspected from
    # each completed training point.
    config.output.save_every = 1
    # torch.compile with dynamic=True handles the variable active-node index tensors
    # produced by torch.where(active_mask) without retracing on mask changes.
    # All model families set supports_compile=True so this is universally safe.
    config.train.compile = True
    config.train.optimizer = str(params["optimizer"])
    config.train.learning_rate = float(params["learning_rate"])
    config.train.min_learning_rate = float(params.get("min_learning_rate", 1e-5))
    config.train.scheduler = str(params.get("scheduler", "cosine"))
    config.train.weight_decay = float(params["weight_decay"])
    config.train.label_smoothing = float(params["label_smoothing"])
    config.model.dropout = float(params["dropout"])
    config.model.stage_widths = [_round_width(base * width_scale) for base in (32, 64, 128)]
    config.model.stage_blocks = block_layout
    config.device = hardware.device
    config.train.amp = hardware.device == "cuda"

    if model_family == "full_block":
        config.model.name = "full_core_block"
        config.adaptive.enabled = False
        config.adaptive.mode = "static_baseline"
        config.graph.enabled = True
        config.graph.mode = "full_block"
        # node_bank_size and max_levels are now swept — fall back to constants for
        # old configs that predate these search dimensions.
        fb_bank = max(64, int(round(float(params.get("node_bank_size", FULL_BLOCK_NODE_BANK_SIZE)))))
        fb_levels = max(1, min(int(params.get("max_levels", FULL_BLOCK_MAX_LEVELS)), 8))
        config.graph.node_bank_size = fb_bank
        config.graph.initial_active_nodes = fb_bank
        config.graph.max_nodes = fb_bank * fb_levels
        config.graph.max_levels = fb_levels
        config.graph.test_level_limits = [fb_levels]
        return config

    config.model.name = "pop_up_graph"
    config.adaptive.enabled = True
    config.adaptive.mode = "pop_up_graph"
    config.graph.enabled = True
    config.graph.mode = "pop_up_graph"
    config.graph.node_bank_size = max(32, int(round(float(params["node_bank_size"]))))
    config.graph.initial_active_nodes = max(
        1,
        min(
            config.graph.node_bank_size - 1,
            int(round(config.graph.node_bank_size * float(params["initial_active_ratio"]))),
        ),
    )
    config.signals.dead_wake_threshold = float(params.get("dead_wake_threshold", 0.3))
    config.signals.dead_drop_threshold = float(params.get("dead_drop_threshold", 0.05))
    # Enforce dead_drop < dead_wake: if the sampler produced an inverted pair, clamp
    # dead_drop down to leave a 0.01 gap below dead_wake.
    _max_drop = max(0.01, config.signals.dead_wake_threshold - 0.01)
    config.signals.dead_drop_threshold = min(config.signals.dead_drop_threshold, _max_drop)
    config.graph.max_nodes = max(
        max(64, int(round(float(params["soft_node_budget"])))),
        config.graph.node_bank_size,
    )
    # Pop depth is derived from the total node budget and per-level bank size, but
    # capped at 8.  Without a cap, large node_bank_size / small soft_node_budget
    # combinations can produce max_levels=17+ which pre-allocates thousands of
    # empty node slots (observed 96 % waste in early trials).  8 levels is more
    # than enough hierarchical depth for the datasets in scope.
    config.graph.max_levels = min(8, _levels_from_node_budget(
        config.graph.node_bank_size,
        config.graph.max_nodes,
    ))
    config.graph.test_level_limits = [config.graph.max_levels]
    config.grouping.target_group_size = int(params["target_group_size"])
    config.grouping.min_group_size = int(params["min_group_size"])
    config.grouping.max_group_size = int(params["max_group_size"])
    config.grouping.tightness = float(params["tightness"])
    config.grouping.attention_weight = float(params["attention_weight"])
    config.grouping.max_memberships_per_node = int(params["max_memberships_per_node"])
    config.grouping.cofire_threshold = float(params["cofire_threshold"])
    config.grouping.merge_threshold = float(params["merge_threshold"])
    config.grouping.split_threshold = float(params["split_threshold"])
    config.signals.push_weight = float(params["push_weight"])
    config.signals.pull_weight = float(params["pull_weight"])
    config.signals.usage_weight = float(params["usage_weight"])
    config.signals.dead_usage_weight = float(params.get("dead_usage_weight", 0.8))
    config.signals.cofire_weight = float(params.get("cofire_weight", 0.8))
    config.signals.attention_weight = float(params["signal_attention_weight"])
    config.signals.novelty_weight = float(params["novelty_weight"])
    config.signals.saturation_weight = float(params["saturation_weight"])
    config.signals.redundancy_weight = float(params["redundancy_weight"])
    config.signals.group_size_weight = float(params.get("group_size_weight", 0.5))
    config.signals.node_pull_weight = float(params.get("node_pull_weight", 1.0))
    config.signals.overlap_pull_weight = float(params.get("overlap_pull_weight", 1.0))
    config.signals.exclusivity_weight = float(params.get("exclusivity_weight", 0.0))
    config.signals.class_coherence_weight = float(params.get("class_coherence_weight", 0.0))
    config.signals.ema_decay = float(params["ema_decay"])
    config.signals.idle_usage_pull = float(params.get("idle_usage_pull", 1.0))
    config.signals.idle_attention_pull = float(params.get("idle_attention_pull", 0.5))
    config.signals.node_wake_threshold = float(params["node_wake_threshold"])
    config.signals.promote_threshold = float(params["promote_threshold"])
    # Enforce node_wake <= promote: if the sampler produced an inverted pair, raise
    # node_wake up to promote so both thresholds are at the same level (conservative).
    if config.signals.node_wake_threshold > config.signals.promote_threshold:
        config.signals.node_wake_threshold = config.signals.promote_threshold
    config.signals.node_retire_threshold = float(params["node_retire_threshold"])
    config.signals.demote_threshold = float(params["demote_threshold"])
    # Enforce node_retire >= demote (both negative; retire is "less negative" than demote).
    # If inverted, clamp node_retire up to demote.
    if config.signals.node_retire_threshold < config.signals.demote_threshold:
        config.signals.node_retire_threshold = config.signals.demote_threshold
    config.signals.consensus_checks = int(params["consensus_checks"])
    config.signals.promote_threshold_level_decay = float(params.get("promote_threshold_level_decay", 1.0))
    config.signals.idle_pull_min_group_size = int(params.get("idle_pull_min_group_size", 1))
    config.growth_penalty.base_cost = float(params["base_cost"])
    config.growth_penalty.global_node_exponent = float(params.get("global_node_exponent", 1.15))
    config.growth_penalty.level_node_exponent = float(params.get("level_node_exponent", 1.1))
    config.growth_penalty.group_size_exponent = float(params.get("group_size_exponent", 1.05))
    config.growth_penalty.group_exponent = float(params["group_exponent"])
    config.growth_penalty.level_exponent = float(params["level_exponent"])
    config.growth_penalty.soft_node_budget = max(
        64, int(round(float(params["soft_node_budget"])))
    )
    config.growth_penalty.hard_node_budget = max(
        config.growth_penalty.soft_node_budget, config.graph.max_nodes
    )
    config.adaptive.cooldown_epochs = int(params["cooldown_epochs"])
    config.adaptive.grow_threshold = float(params.get("grow_threshold", 1.0))
    # Ensure the network never starts above its own growth ceiling.
    # If initial_active_nodes / node_bank_size >= grow_threshold, every add_node
    # proposal is blocked from batch 1 and the network can never add nodes normally.
    # Clamp initial_active_nodes to stay strictly below the threshold.
    _max_initial = max(1, int(config.graph.node_bank_size * config.adaptive.grow_threshold) - 1)
    config.graph.initial_active_nodes = min(config.graph.initial_active_nodes, _max_initial)
    config.graph.push_node_strategy = str(params.get("push_node_strategy", "first_member"))
    config.graph.connectivity_mode = str(params.get("connectivity_mode", "previous_groups_only"))
    config.grouping.level_fanout = int(params.get("level_fanout", 1))
    config.automation.cooldown_epochs = int(params["cooldown_epochs"])
    config.automation.proposal_limit = int(params["proposal_limit"])
    config.automation.accept_loss_increase = float(params["accept_loss_increase"])
    config.automation.accept_accuracy_drop = float(params["accept_accuracy_drop"])
    config.factor_adaptation.learning_rate = float(params.get("factor_adaptation_rate", 0.0))
    config.factor_adaptation.max_adjustment = float(
        params.get("factor_adaptation_max_adjustment", 0.0)
    )
    config.factor_adaptation.enabled = (
        config.factor_adaptation.learning_rate > 0.0
        and config.factor_adaptation.max_adjustment > 0.0
    )
    config.factor_adaptation.sensitivities = {
        factor_name: float(params.get(f"{factor_name}_sensitivity", 0.0))
        for factor_name in ADAPTIVE_FACTOR_NAMES
    }
    return config


def _score_from_summary(summary: dict[str, Any], objective: str = DEFAULT_OBJECTIVE) -> float:
    """Score a trial summary using the configured objective.

    Accuracy-based objective score multiplied by a small quality bonus so that
    configs which produce smooth-line trajectories are preferred for repetition
    over configs that hit equivalent accuracy via chaotic growth.

    The bonus tops out at +10 % at quality = 1.0.  It never overrides a clear
    accuracy winner, but it breaks ties and amplifies configs that learned the
    right way.  Trials without a quality score (old data, static baseline) are
    scored identically to before — the bonus is only applied when quality > 0.
    """
    trial_like = {
        "best_val_accuracy": summary.get("best_val_accuracy", 0.0),
        "run_seconds": summary.get("run_seconds", 0.0),
        "active_parameter_count": summary.get("active_parameter_count"),
        "parameter_count": summary.get("parameter_count"),
    }
    base_score = objective_score(trial_like, objective)
    quality_score = float(summary.get("quality_score", 0.0))
    if quality_score > 0.0:
        base_score *= 1.0 + 0.10 * quality_score
    return base_score


def _next_trial_id(trials: list[dict[str, Any]]) -> int:
    if not trials:
        return 1
    return max(int(trial["trial_id"]) for trial in trials) + 1


def _next_family_trial_number(trials: list[dict[str, Any]], model_family: str) -> int:
    return sum(1 for trial in trials if trial.get("model_family") == model_family) + 1


def prune_inert_trials(
    project_root: Path,
    profile_name: str,
    statuses: tuple[str, ...] = ("failed", "interrupted"),
) -> int:
    """Remove trial records that carry no analytical value.

    Failed and interrupted trials never appear in coverage, importance, or
    proximity calculations — those exclusively use ``status == 'completed'``
    records.  Keeping them around bloats the trial list, inflates trial-ID
    counters, and can mislead any report that counts total trials.  This
    function removes them and returns the count of records pruned.

    Only trials whose status is in ``statuses`` are removed; completed and
    running trials are always preserved.  An event is appended to the profile
    log so the pruning is traceable.
    """
    trials = _read_trials(project_root, profile_name)
    before = len(trials)
    kept = [t for t in trials if t.get("status") not in statuses]
    removed = before - len(kept)
    if removed > 0:
        _write_trials(project_root, profile_name, kept)
        _append_event(
            project_root,
            profile_name,
            {
                "type": "inert_trials_pruned",
                "removed": removed,
                "statuses_pruned": list(statuses),
                "remaining": len(kept),
            },
        )
    return removed


def _mark_stale_running_trials(project_root: Path, profile_name: str) -> None:
    trials = _read_trials(project_root, profile_name)
    changed = False
    for trial in trials:
        if trial.get("status") == "running":
            trial["status"] = "interrupted"
            trial["completed_at"] = now_iso()
            changed = True
    if changed:
        _write_trials(project_root, profile_name, trials)
        _append_event(project_root, profile_name, {"type": "stale_trials_marked_interrupted"})


def _profile_summary_payload(
    settings: AnalysisSettings, profile: dict[str, Any], trials: list[dict[str, Any]]
) -> dict[str, Any]:
    completed_total = len(_completed_trials(trials))
    best_by_model: dict[str, float | None] = {}
    counts_by_model: dict[str, int] = {}
    for family in MODEL_FAMILIES:
        completed = _completed_trials(trials, family)
        counts_by_model[family] = len(completed)
        best_by_model[family] = (
            max(
                (objective_score(trial, settings.objective) for trial in completed),
                default=None,
            )
            if completed
            else None
        )
    coverage = {
        family: round(_coverage_ratio(settings, trials, family), 4) for family in MODEL_FAMILIES
    }
    coverage_done, coverage_fraction = _coverage_complete(settings, trials)
    goal_progress = _goal_progress(settings, trials)
    goal_done = all(p["complete"] for p in goal_progress.values())
    # A profile is fully done when both KDE coverage and all family goals are met.
    # If coverage is done but goals aren't, keep running to validate top configs.
    done = coverage_done and goal_done
    if done:
        done_reason = "full_layout_achieved"
    elif coverage_done:
        done_reason = "coverage_done_awaiting_goal_validation"
    else:
        done_reason = ""
    summary = {
        "name": settings.name,
        "dataset": "all-combinations",  # co_datasets explored as a search dimension
        "iteration_cap": settings.auto_epoch_cap,
        "status": profile.get("status", "idle"),
        "stop_reason": profile.get("stop_reason", ""),
        "started_trials": len(trials),
        "completed_trials": completed_total,
        "running_trials": sum(1 for trial in trials if trial.get("status") == "running"),
        "max_trials": settings.max_trials,
        "coverage_target": settings.coverage_target,
        "max_epochs": settings.max_epochs,
        "coverage": coverage,
        "coverage_fraction": round(coverage_fraction, 4),
        "completed_by_model": counts_by_model,
        "best_score": best_by_model,
        "next_model_family": _choose_next_model(settings, trials),
        "epoch_coverage_depth": {
            family: epoch_coverage_depth(settings, trials, family) for family in MODEL_FAMILIES
        },
        "goal_progress": goal_progress,
        "goal_done": goal_done,
        "done": done,
        "done_reason": done_reason,
    }
    return summary


def refresh_analysis_predictions(project_root: Path, profile_name: str) -> list[dict[str, Any]]:
    # Stub — predictions.json reserved for future use (e.g. GP surrogate predictions).
    # Currently always empty; call sites are kept for forward compatibility.
    return []


def refresh_analysis_summary(project_root: Path, profile_name: str) -> dict[str, Any]:
    profile = _read_profile(project_root, profile_name)
    settings = _settings_from_payload(profile.get("settings", {}))
    trials = _read_trials(project_root, profile_name)
    summary = _profile_summary_payload(settings, profile, trials)
    _write_json(_profile_paths(project_root, profile_name)["summary"], summary)
    _write_profile_export_bundle(project_root, profile_name, profile, trials, summary)
    if summary["done"] and profile.get("status") == "running":
        profile["status"] = "completed"
        profile["stop_reason"] = summary["done_reason"]
        profile["updated_at"] = now_iso()
        _write_profile(project_root, profile_name, profile)
        _append_event(
            project_root,
            profile_name,
            {"type": "profile_completed", "reason": summary["done_reason"]},
        )
    return summary


def prepare_next_analysis_trial(project_root: Path, profile_name: str) -> dict[str, Any] | None:
    profile = _read_profile(project_root, profile_name)
    if not profile:
        return None
    settings = _settings_from_payload(profile.get("settings", {}))
    trials = _read_trials(project_root, profile_name)
    summary = refresh_analysis_summary(project_root, profile_name)
    refresh_analysis_predictions(project_root, profile_name)
    if profile.get("status") != "running" or summary["done"]:
        return None

    model_family = _choose_next_model(settings, trials)

    # Guard: if there is already a "running" trial for this family, return it
    # rather than creating a new one.  This prevents ghost records accumulating
    # when the GUI's in-memory active-trials dict gets out of sync with the JSON
    # (e.g. after a crash, rapid stop/start, or timer re-entry).
    #
    # Zombie exception: a running trial started more than _ZOMBIE_HOURS ago was
    # almost certainly killed by a program restart.  Mark it interrupted and
    # fall through to create a fresh trial so the family doesn't stay locked.
    _ZOMBIE_HOURS = 6
    for existing in trials:
        if existing.get("status") == "running" and existing.get("model_family") == model_family:
            started_raw = existing.get("started_at", "")
            _is_zombie = False
            if started_raw:
                try:
                    started_dt = datetime.fromisoformat(started_raw.replace("Z", "+00:00"))
                    if started_dt.tzinfo is None:
                        started_dt = started_dt.replace(tzinfo=timezone.utc)
                    age_hours = (
                        datetime.now(timezone.utc) - started_dt
                    ).total_seconds() / 3600.0
                    _is_zombie = age_hours >= _ZOMBIE_HOURS
                except (ValueError, TypeError):
                    pass
            if not _is_zombie:
                return existing
            # Zombie — retire it and create a replacement.
            existing["status"] = "interrupted"
            existing["completed_at"] = now_iso()
            _write_trials(project_root, profile_name, trials)
            _append_event(
                project_root,
                profile_name,
                {
                    "type": "trial_interrupted",
                    "trial_id": existing.get("trial_id"),
                    "model_family": model_family,
                    "reason": "zombie_trial_expired",
                    "age_hours": round(age_hours, 2),
                },
            )
            break
    repeat_source = _select_repeat_source(trials, model_family)
    if repeat_source is None:
        rng = random.Random(
            settings.random_seed + len(trials) * 101 + (0 if model_family == "full_block" else 1)
        )
        candidates = _candidate_pool(settings, trials, model_family, rng, settings.objective)
        candidate = candidates[0]
        params = candidate["params"]
        fingerprint = candidate["fingerprint"]
        search_score = candidate["coverage_score"]
        repeat_of_trial_id = None
    else:
        params = dict(repeat_source.get("params", {}))
        params.pop("max_levels", None)
        # Back-fill any search parameters that were added to the space after
        # this trial ran (old trials simply won't have those keys).  Use the
        # known effective default so the fingerprint reflects what the trial
        # actually did, rather than crashing with a KeyError.
        _FB_PARAM_DEFAULTS: dict[str, Any] = {
            "node_bank_size": FULL_BLOCK_NODE_BANK_SIZE,
            "max_levels": FULL_BLOCK_MAX_LEVELS,
        }
        for _p in _parameters_for_model(settings, model_family):
            if _p.name not in params:
                if _p.name in _FB_PARAM_DEFAULTS:
                    params[_p.name] = _FB_PARAM_DEFAULTS[_p.name]
                elif _p.minimum is not None:
                    params[_p.name] = _p.minimum
                elif _p.choices:
                    params[_p.name] = _p.choices[0]
        fingerprint = _fingerprint_from_parameters(
            model_family,
            params,
            _parameters_for_model(settings, model_family),
        )
        search_score = float(repeat_source.get("search_score", 0.0))
        repeat_of_trial_id = int(repeat_source.get("trial_id", 0))

    # ── Dead-zone epoch cap ───────────────────────────────────────────────────
    # Two complementary checks cap the epoch budget of new candidates that are
    # likely to waste compute.  Repeats are never capped — they target known-good
    # regions.  The original sampled params are preserved in _sampled_params and
    # stored in the trial record untouched so the coverage/sparsity system sees
    # the correct sampled value; the capped epoch only flows into the config.
    #
    # Check A — proximity (multi-dimensional):
    #   If the candidate is clearly closer to bad trials than good ones in the
    #   full importance-weighted parameter space, scale down by the proximity ratio.
    #   Works well once ≥10 trials exist; fires less often in very high-D spaces.
    #
    # Check B — epoch overshoot (1-dimensional, always reliable):
    #   If the epoch parameter has a negative Spearman rank correlation with score
    #   (longer → worse) AND the sampled epoch is more than 2× the longest epoch
    #   value seen among the top-quartile trials, the sample has overshot the
    #   proven good range.  Cap it back to that ceiling.  The ceiling rises
    #   automatically as good long-epoch runs are discovered, so the constraint
    #   stays adaptive rather than fixed.
    _sampled_params = params  # reference to original — no copy yet
    _dead_zone_capped = False
    _dead_zone_epochs_actual: int | None = None
    if repeat_of_trial_id is None:
        _dead_zone_completed = _completed_trials(trials, model_family)
        if len(_dead_zone_completed) >= 10:
            _dz_parameters = _parameters_for_model(settings, model_family)
            _dz_weights = _importance_weights(settings, trials, model_family)
            _dz_k = max(2, len(_dead_zone_completed) // 4)
            _dz_scored = sorted(
                _dead_zone_completed,
                key=lambda t: objective_score(t, settings.objective),
                reverse=True,
            )

            # ── Check A: proximity-based cap ─────────────────────────────
            _dz_top_prox = _win_region_proximity(
                params, _dz_scored[:_dz_k], _dz_parameters, _dz_weights
            )
            _dz_bot_prox = _win_region_proximity(
                params, _dz_scored[-_dz_k:], _dz_parameters, _dz_weights
            )
            if _dz_bot_prox > _dz_top_prox * 1.5 and _dz_bot_prox > 0.1:
                _dz_cap = max(0.25, _dz_top_prox / max(_dz_bot_prox, 1e-9))
                _dz_base = float(params.get("epochs", settings.auto_epoch_cap))
                _dead_zone_epochs_actual = max(4, int(_dz_base * _dz_cap))
                params = dict(params)
                params["epochs"] = _dead_zone_epochs_actual
                _dead_zone_capped = True

            # ── Check B: epoch overshoot cap ──────────────────────────────
            # Only applies when epochs wasn't already capped by Check A.
            if not _dead_zone_capped:
                _ep_importance = next(
                    (r["rho"] for r in param_importance(trials, model_family, settings.objective)
                     if r["parameter"] == "epochs"),
                    0.0,
                )
                if _ep_importance < -0.15:
                    # Top-quartile max: the longest epoch value found in a good trial.
                    # Using max (not median) preserves headroom for long-epoch configs
                    # that genuinely work; the ceiling rises as new ones are found.
                    _top_epoch_vals = sorted(
                        t["params"]["epochs"]
                        for t in _dz_scored[:_dz_k]
                        if t.get("params", {}).get("epochs") is not None
                    )
                    if _top_epoch_vals:
                        _top_max_epoch = _top_epoch_vals[-1]
                        _epoch_ceiling = _top_max_epoch * 2
                        _sampled_epoch = float(params.get("epochs", _epoch_ceiling))
                        if _sampled_epoch > _epoch_ceiling:
                            # Cap fraction pulls the sample back to the ceiling.
                            # Continuous: the further the overshoot, the harder the cap.
                            _ep_cap_frac = _epoch_ceiling / _sampled_epoch
                            _dead_zone_epochs_actual = max(4, int(_sampled_epoch * _ep_cap_frac))
                            params = dict(params)
                            params["epochs"] = _dead_zone_epochs_actual
                            _dead_zone_capped = True

    trial_id = _next_trial_id(trials)
    family_trial_number = _next_family_trial_number(trials, model_family)
    trial_code = f"training-{trial_id:04d}"
    repeat_iteration = _fingerprint_run_count(trials, model_family, fingerprint) + 1
    repeat_suffix = f"-repeat-{repeat_iteration:02d}" if repeat_of_trial_id is not None else ""
    experiment_name = (
        f"{_slugify(settings.name)}-{model_family}-train-{family_trial_number:04d}{repeat_suffix}"
    )
    config = _apply_parameters_to_config(settings, model_family, params)
    config.experiment_name = experiment_name
    config.seed = settings.random_seed + trial_id
    hardware = detect_hardware_plan(settings.auto_epoch_cap)

    config_path = _profile_paths(project_root, profile_name)["configs"] / f"{trial_code}.toml"

    # Every analysis trial starts from fresh random weights. Repeats reuse the
    # same sampled parameters, not a prior trained checkpoint.
    config.train.warm_start_checkpoint = ""

    save_config(config, config_path)

    trial = {
        "trial_id": trial_id,
        "trial_code": trial_code,
        "family_trial_number": family_trial_number,
        "experiment_name": experiment_name,
        "model_family": model_family,
        "model_label": MODEL_FAMILY_LABELS[model_family],
        "status": "running",
        "config_path": str(config_path),
        # Original sampled params — used by the coverage system to know what
        # regions have actually been explored.  Never contains the dead-zone
        # epoch cap so coverage scores stay accurate.
        "params": _sampled_params,
        # Actual values used for training — may differ from params due to rounding
        # or capping (e.g. epochs capped at max_epochs, batch_size rounded to pow2).
        "epochs_cap": config.train.epochs,
        "dead_zone_capped": _dead_zone_capped,
        "dead_zone_epochs_actual": _dead_zone_epochs_actual,
        "batch_size_actual": config.data.batch_size,
        "node_bank_size_actual": config.graph.node_bank_size,
        "max_levels_actual": config.graph.max_levels,
        "fingerprint": fingerprint,
        "search_score": search_score,
        "fresh_model": True,
        "warm_start_checkpoint": "",
        "is_repeat": repeat_of_trial_id is not None,
        "repeat_of_trial_id": repeat_of_trial_id,
        "repeat_iteration": repeat_iteration,
        "started_at": now_iso(),
        "completed_at": "",
        "run_dir": "",
        "score": None,
        "device": hardware.device,
        "batch_size": config.data.batch_size,
        "num_workers": hardware.num_workers,
        "hardware_label": hardware.label,
    }
    trials.append(trial)
    _write_trials(project_root, profile_name, trials)
    _append_event(
        project_root,
        profile_name,
        {
            "type": "trial_started",
            "trial_id": trial_id,
            "model_family": model_family,
            "experiment_name": experiment_name,
            "search_score": search_score,
            "fresh_model": True,
            "warm_start_checkpoint": "",
            "is_repeat": repeat_of_trial_id is not None,
            "repeat_of_trial_id": repeat_of_trial_id,
            "repeat_iteration": repeat_iteration,
            "dead_zone_capped": _dead_zone_capped,
            "dead_zone_epochs_actual": _dead_zone_epochs_actual,
        },
    )
    append_jsonl(
        _profile_paths(project_root, profile_name)["profile_log"],
        {
            "time": now_iso(),
            "event": "trial_started",
            "trial_id": trial_id,
            "model_family": model_family,
            "experiment_name": experiment_name,
            "fingerprint": fingerprint,
            "fresh_model": True,
            "warm_start_checkpoint": "",
            "repeat_of_trial_id": repeat_of_trial_id,
            "repeat_iteration": repeat_iteration,
            "params": _sampled_params,
            "dead_zone_capped": _dead_zone_capped,
            "dead_zone_epochs_actual": _dead_zone_epochs_actual,
        },
    )
    return trial


def finalize_analysis_trial(
    project_root: Path,
    profile_name: str,
    trial_id: int,
    run_summary: dict[str, Any] | None,
    run_dir: str | None,
    status: str,
    failure_reason: str = "",
) -> dict[str, Any] | None:
    trials = _read_trials(project_root, profile_name)
    trial = next((row for row in trials if int(row["trial_id"]) == int(trial_id)), None)
    if trial is None:
        return None
    trial["status"] = status
    trial["completed_at"] = now_iso()
    trial["run_dir"] = run_dir or ""
    if run_summary is not None and status == "completed":
        # Promote every field from the run summary to a top-level key so all
        # results are directly queryable without digging into the summary blob.
        trial["best_val_accuracy"] = run_summary.get("best_val_accuracy", 0.0)
        trial["test_accuracy"] = run_summary.get("test_accuracy", 0.0)
        trial["test_loss"] = run_summary.get("test_loss")
        trial["run_seconds"] = run_summary.get("run_seconds", 0.0)
        trial["epochs_run"] = run_summary.get("epochs_run")
        trial["best_epoch"] = run_summary.get("best_epoch")
        trial["early_stopped"] = run_summary.get("early_stopped", False)
        trial["co_training"] = run_summary.get("co_training", False)
        trial["adaptive_enabled"] = run_summary.get("adaptive_enabled", False)
        trial["parameter_count"] = run_summary.get("parameter_count")
        trial["active_parameter_count"] = run_summary.get("active_parameter_count")
        trial["forward_flops_per_sample"] = run_summary.get("forward_flops_per_sample")
        # Graph topology events — how much the architecture mutated during training.
        trial["grow_events"] = run_summary.get("grow_events", 0)
        trial["drop_events"] = run_summary.get("drop_events", 0)
        trial["split_events"] = run_summary.get("split_events", 0)
        trial["merge_events"] = run_summary.get("merge_events", 0)
        # Final topology state.
        trial["active_nodes"] = run_summary.get("active_nodes")
        trial["active_groups"] = run_summary.get("active_groups")
        trial["active_levels"] = run_summary.get("active_levels")
        # Group collapse flag: all groups merged into one after meaningful training.
        # Used by scoring (85% penalty) and KDE weighting (near-zero influence)
        # so collapsed configs don't get repeated and don't contaminate the sampler.
        _ag = int(trial.get("active_groups") or 2)
        _er = int(trial.get("epochs_run") or 0)
        trial["group_collapsed"] = bool(_ag <= 1 and _er >= 10)
        trial["max_net_pressure"] = run_summary.get("max_net_pressure")
        trial["min_gap_to_fire"] = run_summary.get("min_gap_to_fire")
        # Growth quality scores — where the trial's trajectory sat between chaos and perfect.
        trial["quality_score"] = run_summary.get("quality_score", 0.0)
        trial["consolidation_quality"] = run_summary.get("consolidation_quality", 0.0)
        trial["projection_quality"] = run_summary.get("projection_quality", 0.0)
        trial["num_categories"] = run_summary.get("num_categories")
        # Score using the profile's configured objective so that repeat-selection
        # and summary rankings reflect the actual optimisation goal, not raw accuracy.
        # Call objective_score on the now-fully-populated trial dict so that the
        # dataset ceiling, collapse penalty, and active parameter count are all
        # available — the same context the temperature field uses.  Apply the
        # quality bonus on top so that clean learners are preferred for repetition.
        _profile_data_score = _read_profile(project_root, profile_name)
        _settings_score = _settings_from_payload(_profile_data_score.get("settings", {}))
        _base_score = objective_score(trial, _settings_score.objective)
        _quality = float(run_summary.get("quality_score", 0.0))
        trial["score"] = _base_score * (1.0 + 0.10 * _quality) if _quality > 0.0 else _base_score
        trial["summary"] = run_summary
    else:
        trial["failure_reason"] = failure_reason or status
        trial["score"] = None
    _write_trials(project_root, profile_name, trials)
    if status == "completed":
        _prune_family_checkpoints(trials, str(trial.get("model_family", "")), project_root)
        # Archive old run directories when disk usage exceeds the threshold.
        # Reads the threshold from the stored profile settings so it reflects
        # whatever value the user configured when starting the profile.
        _profile_data = _read_profile(project_root, profile_name)
        _settings = _settings_from_payload(_profile_data.get("settings", {}))
        _threshold = int(_settings.archive_threshold_gb * 1024**3)
        _maybe_archive_old_runs(trials, profile_name, project_root, _threshold)
        # Write back — archiving mutates trial dicts (adds epoch_curve, edit_timeline, archived).
        _write_trials(project_root, profile_name, trials)
    _append_event(
        project_root,
        profile_name,
        {
            "type": "trial_finished",
            "trial_id": trial_id,
            "status": status,
            "run_dir": run_dir or "",
            "score": trial.get("score"),
            "failure_reason": failure_reason,
        },
    )
    append_jsonl(
        _profile_paths(project_root, profile_name)["profile_log"],
        {
            "time": now_iso(),
            "event": "trial_finished",
            "trial_id": trial_id,
            "status": status,
            "experiment_name": trial.get("experiment_name", ""),
            "model_family": trial.get("model_family", ""),
            "fingerprint": trial.get("fingerprint", ""),
            "repeat_of_trial_id": trial.get("repeat_of_trial_id"),
            "repeat_iteration": trial.get("repeat_iteration"),
            "score": trial.get("score"),
            "best_val_accuracy": trial.get("best_val_accuracy"),
            "test_accuracy": trial.get("test_accuracy"),
            "run_seconds": trial.get("run_seconds"),
            "run_dir": run_dir or "",
            "failure_reason": failure_reason,
        },
    )
    refresh_analysis_predictions(project_root, profile_name)
    summary = refresh_analysis_summary(project_root, profile_name)
    profile = _read_profile(project_root, profile_name)
    _write_profile_export_bundle(project_root, profile_name, profile, trials, summary)
    return trial


def resume_analysis_profile(project_root: Path, settings: AnalysisSettings) -> dict[str, Any]:
    ensure_analysis_profile(project_root, settings)
    _mark_stale_running_trials(project_root, settings.name)
    profile = _read_profile(project_root, settings.name)
    profile["status"] = "running"
    profile["stop_reason"] = ""
    profile["settings"] = asdict(settings)
    profile["updated_at"] = now_iso()
    _write_profile(project_root, settings.name, profile)
    refresh_analysis_predictions(project_root, settings.name)
    refresh_analysis_summary(project_root, settings.name)
    _append_event(project_root, settings.name, {"type": "profile_resumed"})
    return profile


def run_headless(project_root: Path, profile_name: str) -> int:
    """Drive the analysis loop without a GUI — runs trials until the profile
    reaches its configured ``max_trials`` or is manually stopped (profile
    ``status`` written to ``"stopped"``).

    Returns 0 on clean completion, 1 if the profile could not be loaded.
    """
    from adaptive_layers.config import load_config
    from adaptive_layers.trainer import train_experiment

    profile = _read_profile(project_root, profile_name)
    if not profile:
        print(
            f"[headless] Profile '{profile_name}' not found under {project_root / 'profiles'}",
            file=sys.stderr,
        )
        return 1

    settings = _settings_from_payload(profile.get("settings", {}))
    resume_analysis_profile(project_root, settings)
    print(f"[headless] Starting profile '{profile_name}' — max_trials={settings.max_trials}")

    while True:
        # Re-read profile on every iteration so a manual stop (writing status=stopped)
        # is respected promptly.
        profile = _read_profile(project_root, profile_name)
        if profile.get("status") != "running":
            print(f"[headless] Profile status is '{profile.get('status')}' — stopping.")
            break

        trial = prepare_next_analysis_trial(project_root, profile_name)
        if trial is None:
            print("[headless] No more trials to run — done.")
            break

        trial_id = int(trial["trial_id"])
        config_path = Path(trial["config_path"])
        experiment_name = trial.get("experiment_name", f"trial-{trial_id}")
        model_family = trial.get("model_family", "?")
        print(
            f"[headless] Trial {trial_id} | {model_family} | {experiment_name} | "
            f"config: {config_path.name}"
        )

        run_dir: str | None = None
        status = "failed"
        failure_reason = ""
        run_summary: dict[str, Any] | None = None
        try:
            config = load_config(config_path)
            result = train_experiment(config)
            run_summary = result.summary
            run_dir = str(result.paths.run_dir)
            status = "completed"
            acc = run_summary.get("best_val_accuracy", 0.0)
            test_acc = run_summary.get("test_accuracy", 0.0)
            print(
                f"[headless] Trial {trial_id} completed — "
                f"val_acc={acc:.4f}  test_acc={test_acc:.4f}  run_dir={run_dir}"
            )
        except KeyboardInterrupt:
            print(f"\n[headless] Interrupted — marking trial {trial_id} as failed.")
            failure_reason = "keyboard_interrupt"
            finalize_analysis_trial(
                project_root, profile_name, trial_id, None, run_dir, "failed", failure_reason
            )
            stop_analysis_profile(project_root, profile_name, "interrupted")
            return 0
        except Exception as exc:  # noqa: BLE001
            failure_reason = str(exc)
            print(f"[headless] Trial {trial_id} failed: {failure_reason}", file=sys.stderr)

        finalize_analysis_trial(
            project_root, profile_name, trial_id, run_summary, run_dir, status, failure_reason
        )

    stop_analysis_profile(project_root, profile_name, "completed")
    return 0
