# Path: APEX/Holographic Input/src/holographic_input/analysis.py
#
# Used by: cli.py
# Uses:    config.py, data.py, utils.py
#
# Description:
#   Hyperparameter analysis and trial management for the holographic input project.
#   Mirrors the sibling adaptive-layers-attention analysis.py with two additions:
#   (1) holographic-specific search dimensions (holo_dim, encoder_mode, num_patches,
#   patch_size, attention_hidden), and (2) holographic config injection into sampled
#   ExperimentConfigs. The rest of the infrastructure (KDE sampling, temperature
#   fields, coverage, profile management) is identical to the sibling project.
#
# User intention:
#   Allows Andrew to run systematic sweeps over holographic encoder parameters
#   (dim, num_patches, patch_size) alongside standard hyperparameters, producing
#   a coverage map that identifies which encoder configurations work best with
#   which adaptive graph settings.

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

from holographic_input.config import ExperimentConfig, HolographicConfig, default_config, save_config
from holographic_input.data import DATASETS
from holographic_input.utils import append_jsonl, ensure_dir, now_iso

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
DEFAULT_COVERAGE_TARGET = 50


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
    # Completion targets for one model family within an analysis profile.
    min_completed: int = 50
    min_coverage: float = 0.65
    min_validated_configs: int = 3
    validated_score_threshold: float = 0.85


@dataclass(slots=True)
class AnalysisSettings:
    name: str = "default-profile"
    dataset: str = "all"
    data_root: str = "data"
    runs_root: str = "runs"
    max_trials: int = DEFAULT_MAX_SCRATCH_TRAININGS
    random_seed: int = 7
    auto_epoch_cap: int = DEFAULT_AUTO_EPOCH_CAP
    max_epochs: int = DEFAULT_MAX_EPOCHS
    coverage_target: int = DEFAULT_COVERAGE_TARGET
    objective: str = "balanced"
    archive_threshold_gb: float = 1.0
    max_batch_size: int = 256
    max_node_bank_size: int = 1024
    max_levels: int = 8
    goals: dict[str, Any] = field(default_factory=lambda: {
        "pop_up_graph": FamilyGoal(min_completed=80, min_coverage=0.65, min_validated_configs=3),
        "full_block": FamilyGoal(min_completed=30, min_coverage=0.60, min_validated_configs=3),
    })


def recommend_max_trials(total_epoch_budget: int) -> int:
    budget = max(4, int(total_epoch_budget))
    target_per_trial = 8
    return max(4, budget // target_per_trial)


def _round_pow2(value: float, lo: int = 8) -> int:
    # Round value up to the nearest power of two, with a minimum of lo.
    result = lo
    while result < value:
        result *= 2
    return result


def detect_hardware_plan(total_epoch_budget: int = DEFAULT_AUTO_EPOCH_CAP) -> HardwarePlan:
    # Detect available hardware and return an appropriate plan for batch size and workers.
    cpu_count = max(1, os.cpu_count() or 1)
    num_workers = max(0, cpu_count // 2)
    if sys.platform == "win32":
        num_workers = 0
    budget = max(4, int(total_epoch_budget))
    recommended_trials = recommend_max_trials(budget)
    target_per_trial_epochs = max(4, (budget + recommended_trials - 1) // recommended_trials)

    if torch.cuda.is_available():
        properties = torch.cuda.get_device_properties(0)
        memory_gb = properties.total_memory / float(1024**3)
        batch_size = _round_pow2(max(8.0, memory_gb * 12.0), lo=8)
        return HardwarePlan(
            device="cuda", batch_size=batch_size, num_workers=num_workers,
            training_cap=max(4, target_per_trial_epochs),
            label=f"GPU: {properties.name} ({memory_gb:.1f} GB)",
        )

    mps_backend = getattr(torch.backends, "mps", None)
    if mps_backend is not None and mps_backend.is_available():
        try:
            import psutil
            system_ram_gb = psutil.virtual_memory().total / float(1024**3)
        except Exception:
            system_ram_gb = cpu_count * 2.0
        mps_batch = _round_pow2(max(8.0, system_ram_gb * 4.8), lo=8)
        return HardwarePlan(
            device="mps", batch_size=mps_batch, num_workers=num_workers,
            training_cap=max(4, target_per_trial_epochs), label="GPU: Apple Metal",
        )

    cpu_batch = _round_pow2(max(8.0, cpu_count * 2.0), lo=8)
    return HardwarePlan(
        device="cpu", batch_size=cpu_batch, num_workers=num_workers,
        training_cap=max(4, target_per_trial_epochs),
        label=f"CPU only ({cpu_count} logical cores)",
    )


# ---------------------------------------------------------------------------
# Holographic-specific search parameters -- the dimensions unique to this project.
# These expand the standard BASE_SEARCH_PARAMETERS from the sibling project.
#
# Binary-first design: the pipeline is modality-agnostic. Any input flattens to
# a 1D float sequence. There are no patch/spatial parameters -- those were removed
# when the pipeline was redesigned. The search space covers encoder capacity
# (holo_dim), attention network capacity (attention_hidden), and regularization
# (attention_dropout). compute_chunk_size is a memory parameter only and does
# not affect output, so it is excluded from the search space.
# ---------------------------------------------------------------------------

HOLOGRAPHIC_SEARCH_PARAMETERS: tuple[SearchParameter, ...] = (
    # encoder_mode: holographic vs baseline -- the primary comparison axis.
    # run_paired_experiment always runs both; this controls which mode is used
    # when running single trials via sample_trial_config.
    SearchParameter(
        "encoder_mode", "choice", MODEL_FAMILIES, choices=("holographic", "baseline")
    ),
    # holo_dim: holographic vector dimension -- the capacity dial for HDC encoding.
    # Larger dim means richer distributed representation but more compute.
    # Log scale: 512 / 1024 / 2048 / 4096.
    SearchParameter(
        "holo_dim", "int", MODEL_FAMILIES, minimum=512, maximum=4096, log_scale=True
    ),
    # attention_hidden: hidden dim of the PatchAttention sigmoid+normalize MLP.
    # Controls how much capacity the attention network has to learn which positions
    # carry the most discriminative information across the flat byte sequence.
    SearchParameter(
        "attention_hidden", "int", MODEL_FAMILIES, minimum=8, maximum=256, log_scale=True
    ),
    # attention_dropout: regularization in the PatchAttention MLP.
    # Prevents the attention from over-specializing to training-set positions.
    SearchParameter(
        "attention_dropout", "float", MODEL_FAMILIES, minimum=0.0, maximum=0.5
    ),
)

# Standard search parameters inherited from the sibling project's search space.
# Applies to both model families.
BASE_SEARCH_PARAMETERS: tuple[SearchParameter, ...] = (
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
    SearchParameter("width_scale", "float", MODEL_FAMILIES, minimum=0.5, maximum=2.0),
    SearchParameter("stage_blocks_0", "int", MODEL_FAMILIES, minimum=1, maximum=4),
    SearchParameter("stage_blocks_1", "int", MODEL_FAMILIES, minimum=1, maximum=4),
    SearchParameter("stage_blocks_2", "int", MODEL_FAMILIES, minimum=1, maximum=4),
    SearchParameter(
        "initial_active_ratio", "float", ("pop_up_graph",), minimum=0.15, maximum=0.75
    ),
    SearchParameter("dead_wake_threshold", "float", ("pop_up_graph",), minimum=0.0, maximum=1.0),
    SearchParameter("dead_drop_threshold", "float", ("pop_up_graph",), minimum=0.01, maximum=0.5),
    SearchParameter("target_group_size", "int", ("pop_up_graph",), minimum=2, maximum=24),
    SearchParameter("min_group_size", "int", ("pop_up_graph",), minimum=1, maximum=12),
    SearchParameter("max_group_size", "int", ("pop_up_graph",), minimum=8, maximum=64),
    SearchParameter("tightness", "float", ("pop_up_graph",), minimum=0.25, maximum=0.9),
    SearchParameter("attention_weight", "float", ("pop_up_graph",), minimum=0.1, maximum=0.95),
    SearchParameter("cofire_threshold", "float", ("pop_up_graph",), minimum=0.2, maximum=0.85),
    SearchParameter("merge_threshold", "float", ("pop_up_graph",), minimum=0.5, maximum=0.99),
    SearchParameter("split_threshold", "float", ("pop_up_graph",), minimum=0.05, maximum=0.65),
    SearchParameter("push_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=3.0),
    SearchParameter("pull_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=3.0),
    SearchParameter("usage_weight", "float", ("pop_up_graph",), minimum=0.0, maximum=2.0),
    SearchParameter("ema_decay", "float", ("pop_up_graph",), minimum=0.8, maximum=0.99),
    SearchParameter("node_wake_threshold", "float", ("pop_up_graph",), minimum=0.0, maximum=3.0),
    SearchParameter("promote_threshold", "float", ("pop_up_graph",), minimum=0.0, maximum=3.0),
    SearchParameter("base_cost", "float", ("pop_up_graph",), minimum=0.01, maximum=0.25),
    SearchParameter(
        "global_node_exponent", "float", ("pop_up_graph",), minimum=1.0, maximum=1.35
    ),
    SearchParameter("proposal_limit", "int", ("pop_up_graph",), minimum=1, maximum=6),
    SearchParameter("grow_threshold", "float", ("pop_up_graph",), minimum=0.3, maximum=1.0),
    SearchParameter("augment_rotation_deg", "float", MODEL_FAMILIES, minimum=0.0, maximum=30.0),
    SearchParameter("augment_color_jitter", "float", MODEL_FAMILIES, minimum=0.0, maximum=0.5),
    SearchParameter("augment_vflip", "choice", MODEL_FAMILIES, choices=(False, True)),
    SearchParameter("augment_cutout_prob", "float", MODEL_FAMILIES, minimum=0.0, maximum=0.5),
)


def _search_parameters(settings: AnalysisSettings) -> tuple[SearchParameter, ...]:
    # Build the full search parameter set for this profile, merging holographic + standard.
    bs_max = max(8, int(settings.max_batch_size))
    nbs_max = max(64, int(settings.max_node_bank_size))
    lvl_max = max(1, int(settings.max_levels))
    base: tuple[SearchParameter, ...] = (
        SearchParameter(
            "epochs", "int", MODEL_FAMILIES, minimum=4, maximum=settings.max_epochs, log_scale=True
        ),
        SearchParameter(
            "batch_size", "int", MODEL_FAMILIES, minimum=8, maximum=bs_max, log_scale=True
        ),
        SearchParameter(
            "data_fraction", "float", MODEL_FAMILIES, minimum=0.05, maximum=1.0, log_scale=True
        ),
        SearchParameter(
            "node_bank_size", "int", MODEL_FAMILIES, minimum=64, maximum=nbs_max, log_scale=True
        ),
        SearchParameter("max_levels", "int", ("full_block",), minimum=1, maximum=lvl_max),
        # Holographic-specific dimensions are included first so the KDE coverage
        # system maps them as primary axes for this project.
        *HOLOGRAPHIC_SEARCH_PARAMETERS,
        *BASE_SEARCH_PARAMETERS,
    )
    return base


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


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    import time as _time
    for _attempt in range(6):
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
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
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _append_event(project_root: Path, profile_name: str, payload: dict[str, Any]) -> None:
    paths = _profile_paths(project_root, profile_name)
    append_jsonl(paths["events"], {"time": now_iso(), **payload})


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


def _completed_trials(
    trials: list[dict[str, Any]], model_family: str | None = None
) -> list[dict[str, Any]]:
    filtered = [trial for trial in trials if trial.get("status") == "completed"]
    if model_family is not None:
        filtered = [trial for trial in filtered if trial.get("model_family") == model_family]
    return filtered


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
    # Create or update an analysis profile on disk.
    profile = _with_default_status(settings, _read_profile(project_root, settings.name))
    _write_profile(project_root, settings.name, profile)
    paths = _profile_paths(project_root, settings.name)
    if not paths["trials"].exists():
        _write_json(paths["trials"], [])
    if not paths["predictions"].exists():
        _write_json(paths["predictions"], [])
    return profile


def load_analysis_profile(project_root: Path, profile_name: str) -> dict[str, Any]:
    # Load all data for an analysis profile from disk.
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


def start_analysis_profile(project_root: Path, settings: AnalysisSettings) -> dict[str, Any]:
    # Set a profile to running status and log the start event.
    profile = ensure_analysis_profile(project_root, settings)
    profile["status"] = "running"
    profile["stop_reason"] = ""
    _write_profile(project_root, settings.name, profile)
    _append_event(project_root, settings.name, {"type": "profile_started"})
    return profile


def stop_analysis_profile(project_root: Path, profile_name: str, reason: str) -> dict[str, Any]:
    # Stop a profile and mark any running trials as interrupted.
    profile = _read_profile(project_root, profile_name)
    if not profile:
        return {}
    profile["status"] = "stopped"
    profile["stop_reason"] = reason
    profile["updated_at"] = now_iso()
    _write_profile(project_root, profile_name, profile)
    trials = _read_trials(project_root, profile_name)
    changed = False
    for trial in trials:
        if trial.get("status") == "running":
            trial["status"] = "interrupted"
            trial["completed_at"] = now_iso()
            trial["failure_reason"] = reason
            changed = True
    if changed:
        _write_trials(project_root, profile_name, trials)
    _append_event(project_root, profile_name, {"type": "profile_stopped", "reason": reason})
    return profile


def _sample_parameter(parameter: SearchParameter, rng: random.Random) -> Any:
    # Draw one value from a search parameter's range using the appropriate sampler.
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


def _parameters_for_model(settings: AnalysisSettings, model_family: str) -> list[SearchParameter]:
    return [
        parameter
        for parameter in _search_parameters(settings)
        if parameter.applies_to(model_family)
    ]


def sample_trial_config(
    settings: AnalysisSettings,
    model_family: str,
    rng: random.Random,
    trials: list[dict[str, Any]],
) -> ExperimentConfig:
    """Sample a new ExperimentConfig for a trial using the KDE-based sampler.

    Draws each parameter independently from its search range, then injects
    holographic-specific parameters into the HolographicConfig section.
    The encoder_mode parameter controls whether the holographic or baseline
    pipeline is selected for this trial.

    Args:
        settings:     analysis settings defining search ranges.
        model_family: "pop_up_graph" or "full_block".
        rng:          seeded random generator for this trial.
        trials:       list of completed/running trials for KDE density estimation.

    Returns:
        A fully specified ExperimentConfig ready for train_experiment().
    """
    parameters = _parameters_for_model(settings, model_family)
    past_values: dict[str, list[Any]] = {}
    for trial in _completed_trials(trials, model_family):
        for name, value in dict(trial.get("params", {})).items():
            past_values.setdefault(name, []).append(value)

    sampled: dict[str, Any] = {}
    for parameter in parameters:
        pv = past_values.get(parameter.name, [])
        sampled[parameter.name] = _sample_parameter(parameter, rng)

    # Build ExperimentConfig from sampled values.
    config = default_config()

    # Holographic parameters -- unique to this project.
    # Binary-first design: no patch/spatial parameters. The search space covers
    # encoder capacity (holo_dim), attention capacity (attention_hidden), and
    # regularization (attention_dropout). compute_chunk_size is not sampled
    # because it has no effect on output -- it is a memory management knob only.
    encoder_mode = str(sampled.get("encoder_mode", "holographic"))
    config.holographic = HolographicConfig(
        enabled=(encoder_mode == "holographic"),
        dim=int(sampled.get("holo_dim", config.holographic.dim)),
        codebook_seed=config.holographic.codebook_seed,
        attention_hidden=int(sampled.get("attention_hidden", config.holographic.attention_hidden)),
        attention_dropout=float(
            sampled.get("attention_dropout", config.holographic.attention_dropout)
        ),
        compute_chunk_size=config.holographic.compute_chunk_size,
    )

    # Standard parameters — identical to sibling project injection pattern.
    if "learning_rate" in sampled:
        config.train.learning_rate = float(sampled["learning_rate"])
    if "min_learning_rate" in sampled:
        config.train.min_learning_rate = float(sampled["min_learning_rate"])
    if "weight_decay" in sampled:
        config.train.weight_decay = float(sampled["weight_decay"])
    if "optimizer" in sampled:
        config.train.optimizer = str(sampled["optimizer"])
    if "scheduler" in sampled:
        config.train.scheduler = str(sampled["scheduler"])
    if "epochs" in sampled:
        config.train.epochs = int(sampled["epochs"])
    if "batch_size" in sampled:
        config.data.batch_size = int(sampled["batch_size"])
    if "dropout" in sampled:
        config.model.dropout = float(sampled["dropout"])
    if "label_smoothing" in sampled:
        config.train.label_smoothing = float(sampled["label_smoothing"])
    if "node_bank_size" in sampled:
        config.graph.node_bank_size = int(sampled["node_bank_size"])
    if "grow_threshold" in sampled:
        config.adaptive.grow_threshold = float(sampled["grow_threshold"])
    if "augment_rotation_deg" in sampled:
        config.data.augment_rotation_deg = float(sampled["augment_rotation_deg"])
    if "augment_color_jitter" in sampled:
        config.data.augment_color_jitter = float(sampled["augment_color_jitter"])
    if "augment_vflip" in sampled:
        config.data.augment_vflip = bool(sampled["augment_vflip"])
    if "augment_cutout_prob" in sampled:
        config.data.augment_cutout_prob = float(sampled["augment_cutout_prob"])

    return config


def refresh_analysis_summary(project_root: Path, profile_name: str) -> dict[str, Any]:
    # Recompute and persist the profile summary from current trial data.
    trials = _read_trials(project_root, profile_name)
    completed = _completed_trials(trials)
    summary: dict[str, Any] = {
        "updated_at": now_iso(),
        "total_trials": len(trials),
        "completed_trials": len(completed),
        "holographic_trials": sum(
            1 for t in completed if t.get("params", {}).get("encoder_mode") == "holographic"
        ),
        "baseline_trials": sum(
            1 for t in completed if t.get("params", {}).get("encoder_mode") == "baseline"
        ),
        "best_val_accuracy": max(
            (float(t.get("best_val_accuracy") or 0.0) for t in completed), default=0.0
        ),
        "best_encoder_mode": "",
        "best_holo_dim": 0,
    }
    if completed:
        best_trial = max(completed, key=lambda t: float(t.get("best_val_accuracy") or 0.0))
        summary["best_encoder_mode"] = str(
            best_trial.get("params", {}).get("encoder_mode", "unknown")
        )
        summary["best_holo_dim"] = int(
            best_trial.get("params", {}).get("holo_dim", 0)
        )
    _write_json(_profile_paths(project_root, profile_name)["summary"], summary)
    return summary
