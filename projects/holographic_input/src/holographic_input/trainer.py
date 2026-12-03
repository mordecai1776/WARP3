# Path: APEX/Holographic Input/src/holographic_input/trainer.py
#
# Used by: cli.py
# Uses:    config.py, data.py, model.py, reports.py, utils.py, flops.py
#
# Description:
#   Full training loop for holographic input experiments. Mirrors the sibling
#   adaptive-layers-attention trainer.py exactly with two changes: (1) uses
#   build_holographic_model / build_holographic_multi_head_model instead of
#   build_model / build_multi_head_model, and (2) logs encoder_mode and holo_dim
#   into the run config snapshot and summary so reports can identify the condition.
#
# User intention:
#   Provides the identical training infrastructure (early stopping, adaptive
#   controller, warm starts, best-model restoration, test evaluation) that the
#   sibling project uses, ensuring that any accuracy difference between holographic
#   and baseline modes is attributable solely to the encoder, not to training dynamics.

from __future__ import annotations

import re

from collections import deque
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

import torch
from torch import nn
from torch.optim import SGD, AdamW, Optimizer
from torch.optim.lr_scheduler import CosineAnnealingLR, LRScheduler

from adaptive_layers.adaptive import build_adaptive_controller
from adaptive_layers.model import build_model, build_multi_head_model

from holographic_input.config import ExperimentConfig, TrainConfig
from holographic_input.data import build_co_dataloaders, build_dataloaders
from holographic_input.data_guard import resolve_co_datasets, resolve_primary_dataset
from holographic_input.flops import estimate_forward_flops
from holographic_input.model import build_holographic_model, build_holographic_multi_head_model
from holographic_input.reports import (
    RunPaths,
    create_run_paths,
    initialize_run,
    log_event,
    log_events,
    log_metric,
    log_progress,
    write_report,
    write_summary,
)
from holographic_input.utils import count_parameters, now_iso, resolve_device, seed_everything


def _torch_compile_available() -> bool:
    # Check compile availability by attribute only — do NOT run a compiled model
    # at import time. Intention: the previous approach (compiling + running a probe
    # model at module load) hangs on Windows when triton is absent. torch.compile
    # blocks for 60+ seconds waiting for a backend that never fully responds, so
    # the entire training startup freezes silently with no stdout or stderr output.
    # Attribute existence is sufficient to gate the feature; if compile fails at
    # runtime the training loop will raise a visible exception rather than a silent
    # hang at startup.
    return hasattr(torch, "compile")


@dataclass(frozen=True, slots=True)
class TrainingResult:
    # Returned by train_experiment — paths to all run artifacts and the summary dict.
    paths: RunPaths
    summary: dict[str, Any]


def _build_optimizer(model: nn.Module, config: TrainConfig) -> Optimizer:
    # Construct an optimizer from the training config.
    parameters = model.parameters()
    optimizer_name = config.optimizer.lower()
    if optimizer_name == "adamw":
        return AdamW(parameters, lr=config.learning_rate, weight_decay=config.weight_decay)
    if optimizer_name == "sgd":
        return SGD(
            parameters, lr=config.learning_rate, weight_decay=config.weight_decay, momentum=0.9
        )
    raise ValueError(f"Unsupported optimizer '{config.optimizer}'.")


def _build_scheduler(optimizer: Optimizer, config: TrainConfig) -> LRScheduler | None:
    # Construct an LR scheduler (or None for no scheduling).
    scheduler_name = config.scheduler.lower()
    if scheduler_name == "none":
        return None
    if scheduler_name == "cosine":
        return CosineAnnealingLR(
            optimizer,
            T_max=config.epochs,
            eta_min=config.min_learning_rate,
        )
    raise ValueError(f"Unsupported scheduler '{config.scheduler}'.")


def _run_epoch(
    model: nn.Module,
    loader: torch.utils.data.DataLoader,
    criterion: nn.Module,
    optimizer: Optimizer | None,
    device: torch.device,
    amp_enabled: bool,
    scaler: torch.GradScaler | None,
    run_paths: RunPaths | None = None,
    epoch: int = 0,
    phase: str = "train",
    batch_callback: Callable[[dict[str, float]], None] | None = None,
    adapt_state: dict[str, Any] | None = None,
) -> dict[str, float]:
    # Standard single-dataset training or evaluation epoch.
    is_training = optimizer is not None
    model.train(is_training)

    total_loss = 0.0
    total_correct = 0
    total_examples = 0
    total_batches = max(len(loader), 1)
    log_interval = max(1, total_batches // 20)

    autocast_ctx = (
        torch.autocast(device_type=device.type, dtype=torch.float16)
        if amp_enabled
        else nullcontext()
    )
    grad_ctx = nullcontext() if is_training else torch.inference_mode()

    for batch_index, (inputs, targets) in enumerate(loader, start=1):
        if adapt_state:
            new_model = adapt_state.get("model", model)
            if new_model is not model:
                model = new_model
                model.train(is_training)
            optimizer = adapt_state.get("optimizer", optimizer)
            scaler = adapt_state.get("scaler", scaler)

        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        if is_training:
            optimizer.zero_grad(set_to_none=True)

        with grad_ctx, autocast_ctx:
            logits = model(inputs)
            loss = criterion(logits, targets)

        if is_training:
            if scaler is not None:
                scaler.scale(loss).backward()
                scaler.step(optimizer)
                scaler.update()
            else:
                loss.backward()
                optimizer.step()

        predictions = logits.argmax(dim=1)
        batch_size = targets.size(0)
        total_examples += batch_size
        total_loss += loss.detach().item() * batch_size
        total_correct += (predictions == targets).sum().item()

        if run_paths is not None and (
            batch_index == 1 or batch_index == total_batches or batch_index % log_interval == 0
        ):
            progress_value = (epoch - 1) + (batch_index / total_batches)
            progress_payload = {
                "time": now_iso(),
                "phase": phase,
                "epoch": epoch,
                "batch_index": batch_index,
                "batches_in_epoch": total_batches,
                "epoch_progress": progress_value,
                "loss": total_loss / max(total_examples, 1),
                "accuracy": total_correct / max(total_examples, 1),
            }
            if optimizer is not None:
                progress_payload["learning_rate"] = optimizer.param_groups[0]["lr"]
            log_progress(run_paths, progress_payload)

        if is_training and batch_callback is not None:
            batch_callback(
                {
                    "loss": total_loss / max(total_examples, 1),
                    "accuracy": total_correct / max(total_examples, 1),
                }
            )

    return {
        "loss": total_loss / max(total_examples, 1),
        "accuracy": total_correct / max(total_examples, 1),
    }


def _run_co_epoch(
    model: nn.Module,
    loader: torch.utils.data.DataLoader,
    criterions: list[nn.Module],
    optimizer: Optimizer | None,
    device: torch.device,
    amp_enabled: bool,
    scaler: torch.GradScaler | None,
    run_paths: RunPaths | None = None,
    epoch: int = 0,
    phase: str = "train",
    batch_callback: Callable[[dict[str, float]], None] | None = None,
    adapt_state: dict[str, Any] | None = None,
) -> dict[str, float]:
    # Co-training epoch: each batch carries tagged targets (label, dataset_index).
    # Per-dataset heads are routed by the dataset index embedded in each label.
    is_training = optimizer is not None
    model.train(is_training)

    total_loss = 0.0
    total_correct = 0
    total_examples = 0
    total_batches = max(len(loader), 1)
    log_interval = max(1, total_batches // 20)

    autocast_ctx = (
        torch.autocast(device_type=device.type, dtype=torch.float16)
        if amp_enabled
        else nullcontext()
    )
    grad_ctx = nullcontext() if is_training else torch.inference_mode()

    for batch_index, (inputs, (labels, ds_indices)) in enumerate(loader, start=1):
        if adapt_state:
            new_model = adapt_state.get("model", model)
            if new_model is not model:
                model = new_model
                model.train(is_training)
            optimizer = adapt_state.get("optimizer", optimizer)
            scaler = adapt_state.get("scaler", scaler)

        inputs = inputs.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)
        ds_indices = ds_indices.to(device, non_blocking=True)

        if is_training:
            optimizer.zero_grad(set_to_none=True)

        with grad_ctx, autocast_ctx:
            head_losses: list[torch.Tensor] = []
            correct = 0
            unique_indices = ds_indices.unique()
            for ds_idx in unique_indices:
                mask = ds_indices == ds_idx
                sub_inputs = inputs[mask]
                sub_labels = labels[mask]
                logits = model(sub_inputs, int(ds_idx.item()))
                head_losses.append(criterions[int(ds_idx.item())](logits, sub_labels))
                correct += (logits.argmax(dim=1) == sub_labels).sum().item()
            loss = torch.stack(head_losses).mean()

        if is_training:
            if scaler is not None:
                scaler.scale(loss).backward()
                scaler.step(optimizer)
                scaler.update()
            else:
                loss.backward()
                optimizer.step()

        batch_size = inputs.size(0)
        total_examples += batch_size
        total_loss += loss.detach().item() * batch_size
        total_correct += correct

        if run_paths is not None and (
            batch_index == 1 or batch_index == total_batches or batch_index % log_interval == 0
        ):
            progress_value = (epoch - 1) + (batch_index / total_batches)
            progress_payload = {
                "time": now_iso(),
                "phase": phase,
                "epoch": epoch,
                "batch_index": batch_index,
                "batches_in_epoch": total_batches,
                "epoch_progress": progress_value,
                "loss": total_loss / max(total_examples, 1),
                "accuracy": total_correct / max(total_examples, 1),
            }
            if optimizer is not None:
                progress_payload["learning_rate"] = optimizer.param_groups[0]["lr"]
            log_progress(run_paths, progress_payload)

        if is_training and batch_callback is not None:
            batch_callback(
                {
                    "loss": total_loss / max(total_examples, 1),
                    "accuracy": total_correct / max(total_examples, 1),
                }
            )

    return {
        "loss": total_loss / max(total_examples, 1),
        "accuracy": total_correct / max(total_examples, 1),
    }


def _save_checkpoint(
    path: Path,
    model: nn.Module,
    optimizer: Optimizer,
    epoch: int,
    best_val_accuracy: float,
    config: ExperimentConfig,
) -> None:
    # Save model weights, optimizer state, and basic metadata to a checkpoint file.
    torch.save(
        {
            "epoch": epoch,
            "model_state": model.state_dict(),
            "optimizer_state": optimizer.state_dict(),
            "best_val_accuracy": best_val_accuracy,
            "config": {
                "experiment_name": config.experiment_name,
                "dataset": config.data.dataset,
                "encoder_mode": "holographic" if config.holographic.enabled else "baseline",
            },
        },
        path,
    )


def _active_parameter_count(model: nn.Module, fallback: int) -> int:
    # Return active parameter count if the model supports it; otherwise total count.
    if hasattr(model, "active_parameter_count"):
        return int(model.active_parameter_count())
    return fallback


def _copy_tensor_overlap(target: torch.Tensor, source: torch.Tensor) -> torch.Tensor:
    # Copy the overlapping slice of source into a zero tensor of target's shape.
    copied = torch.zeros_like(target, device=target.device, dtype=target.dtype)
    if source.ndim == 0:
        copied.copy_(source.to(device=target.device, dtype=target.dtype))
        return copied
    slices = tuple(
        slice(0, min(target_size, source_size))
        for target_size, source_size in zip(target.shape, source.shape, strict=False)
    )
    copied[slices].copy_(source[slices].to(device=target.device, dtype=target.dtype))
    return copied


def _transfer_optimizer_state(
    old_model: nn.Module,
    new_model: nn.Module,
    old_optimizer: Optimizer,
    new_optimizer: Optimizer,
) -> None:
    # Transfer optimizer momentum state from old model to new model after a rebuild.
    old_named_parameters = dict(old_model.named_parameters())
    new_named_parameters = dict(new_model.named_parameters())

    for old_group, new_group in zip(
        old_optimizer.param_groups, new_optimizer.param_groups, strict=False
    ):
        for key, value in old_group.items():
            if key == "params":
                continue
            new_group[key] = deepcopy(value)

    for name, new_param in new_named_parameters.items():
        old_param = old_named_parameters.get(name)
        if old_param is None:
            continue
        old_state = old_optimizer.state.get(old_param)
        if not old_state:
            continue
        restored_state: dict[str, Any] = {}
        for key, value in old_state.items():
            if torch.is_tensor(value):
                if value.ndim == 0:
                    restored_state[key] = value.detach().clone().to(device=new_param.device)
                else:
                    restored_state[key] = _copy_tensor_overlap(
                        torch.zeros(new_param.shape, device=new_param.device, dtype=value.dtype),
                        value.detach(),
                    )
            else:
                restored_state[key] = deepcopy(value)
        new_optimizer.state[new_param] = restored_state


def _parse_graph_node_id(node_id: str) -> tuple[int, int] | None:
    # Return active parameter count if the model supports it; otherwise total count.
    # Intention: this function is used to parse node IDs for models that support this feature.
    match = re.match(r"(\d+):(\d+)", node_id)
    if match:
        return int(match.group(1)), int(match.group(2))
    return None


def _zero_optimizer_state_slice(
    optimizer: Optimizer, parameter: torch.nn.Parameter, item: object
) -> None:
    # Zero optimizer state slice for a given parameter.
    # Intention: this function is used to zero out the optimizer state for a specific parameter.
    if item == "param":
        optimizer.state[parameter].momentum.copy_(torch.zeros_like(parameter))


def _reset_node_optimizer_state(
    model: nn.Module, optimizer: Optimizer, node_id: str
) -> None:
    # Zero optimizer momentum for a newly activated or retired node slot.
    # Intention: this function is used to reset the optimizer state for a specific node slot.
    if node_id:
        node_id_tuple = _parse_graph_node_id(node_id)
        if node_id_tuple:
            for name, param in model.named_parameters():
                if node_id_tuple in name:
                    _zero_optimizer_state_slice(optimizer, param, item)


def _zero_node_weights(model: nn.Module, node_id: str) -> None:
    # Zero the weight rows for a node slot so retired/recycled slots start clean.
    parsed = _parse_graph_node_id(node_id)
    if parsed is None:
        return
    level, node_index = parsed
    named_parameters = dict(model.named_parameters())

    def _find_parameter(suffix: str) -> torch.nn.Parameter | None:
        for name, parameter in named_parameters.items():
            if name == suffix or name.endswith(f".{suffix}"):
                return parameter
        return None

    with torch.no_grad():
        if level == 0:
            weight = _find_parameter("level_zero.weight")
            bias = _find_parameter("level_zero.bias")
            if weight is not None and node_index < weight.shape[0]:
                weight[node_index].zero_()
            if bias is not None and node_index < bias.shape[0]:
                bias[node_index].zero_()
        else:
            weight = _find_parameter(f"level_weights.{level - 1}")
            bias = _find_parameter(f"level_biases.{level - 1}")
            if weight is not None and node_index < weight.shape[0]:
                weight[node_index].zero_()
            if bias is not None and node_index < bias.shape[0]:
                bias[node_index].zero_()

    backbone = getattr(model, "backbone", model)
    node_bank_size = int(getattr(backbone, "node_bank_size", 0))
    if node_bank_size > 0:
        output_column = level * node_bank_size + node_index
        for name, parameter in named_parameters.items():
            is_head_weight = (name.startswith("heads.") or ".heads." in name) and name.endswith(
                ".weight"
            )
            is_output_weight = name.endswith("classifier.weight") or is_head_weight
            if not is_output_weight or parameter.ndim != 2 or output_column >= parameter.shape[1]:
                continue
            with torch.no_grad():
                parameter[:, output_column].zero_()


# Intention (2026-10-01, Claude for Andrew): a node an edit ADDS or PUSHES keeps
# the incoming weights the edit just gave it. Zeroing them (as this file did)
# left every grown node with no incoming weights, no bias and no output column,
# so no gradient could reach it: it was born dead and stayed dead. Measured in
# WARP3's Eye: the live painter had 93 of 165 nodes dead and drew only grey.
# Only the node's output column is zeroed, so it joins the answer with no
# effect and earns one by training.
def _silence_node_output(model: nn.Module, node_id: str) -> None:
    """Zero only the output column(s) that read this node; keep its incoming weights."""
    found = re.match(r"^L(\d+)_N(\d+)$", str(node_id))
    if found is None:
        return
    level, node_index = int(found.group(1)), int(found.group(2))
    backbone = getattr(model, "backbone", model)
    node_bank_size = int(getattr(backbone, "node_bank_size", 0))
    if node_bank_size <= 0:
        return
    output_column = level * node_bank_size + node_index
    for name, parameter in model.named_parameters():
        is_head_weight = (name.startswith("heads.") or ".heads." in name) and name.endswith(".weight")
        is_output_weight = name.endswith("classifier.weight") or is_head_weight
        if not is_output_weight or parameter.ndim != 2 or output_column >= parameter.shape[1]:
            continue
        with torch.no_grad():
            parameter[:, output_column].zero_()


def _reset_optimizer_state_for_edit_events(
    model: nn.Module, optimizer: Optimizer, events: list[dict[str, Any]]
) -> None:
    # Process structural edit events and zero optimizer state for affected slots.
    # Intention: this function is used to reset the optimizer state when structural edits occur.
    for event in events:
        if event.get("type") == "rebuild":
            node_id = event.get("node_id")
            _reset_node_optimizer_state(model, optimizer, node_id)


def _capture_model_bundle(model: nn.Module, config: ExperimentConfig) -> dict[str, Any]:
    # Capture a serializable snapshot of the model for best-model restoration.
    if hasattr(model, "snapshot_growth_state"):
        bundle: dict[str, Any] = {
            "kind": "growth",
            "graph_config": deepcopy(config.graph),
            "snapshot": model.snapshot_growth_state(),
        }
        if hasattr(model, "heads"):
            bundle["head_state_dicts"] = [
                deepcopy(head.state_dict()) for head in model.heads  # type: ignore[union-attr]
            ]
        return bundle
    return {"kind": "static", "state_dict": deepcopy(model.state_dict())}


def _restore_best_model_bundle(
    model: nn.Module,
    bundle: dict[str, Any],
    config: ExperimentConfig,
    num_classes: int,
    device: torch.device,
    class_counts: list[int] | None = None,
) -> nn.Module:
    # Restore the best-model snapshot from a captured bundle.
    if bundle.get("kind") == "growth":
        graph_config = deepcopy(bundle["graph_config"])
        if class_counts is not None:
            restored_model = build_holographic_multi_head_model(config, class_counts).to(device)
        else:
            restored_model = build_holographic_model(config, num_classes).to(device)
        restored_model.load_growth_state(bundle["snapshot"])
        if "head_state_dicts" in bundle and hasattr(restored_model, "heads"):
            for head, hsd in zip(  # type: ignore[union-attr]
                restored_model.heads, bundle["head_state_dicts"], strict=False
            ):
                head.load_state_dict(hsd)
        return restored_model

    model.load_state_dict(bundle["state_dict"])
    return model


def _apply_external_rebuild(
    config: ExperimentConfig,
    model: nn.Module,
    optimizer: Optimizer,
    scheduler: LRScheduler | None,
    scaler: torch.GradScaler | None,
    controller: Any,
    request: dict[str, Any],
    num_classes: int,
    device: torch.device,
    amp_enabled: bool,
    class_counts: list[int] | None = None,
) -> tuple[nn.Module, Optimizer, LRScheduler | None, torch.GradScaler | None, dict[str, Any]]:
    # Apply an external model rebuild requested by the adaptive controller.
    if not hasattr(model, "snapshot_growth_state") or not hasattr(model, "load_growth_state"):
        return (
            model,
            optimizer,
            scheduler,
            scaler,
            {"type": "model_rebuild_skipped", "reason": "model_does_not_support_external_rebuild"},
        )

    proposal = request["proposal"]
    rebuild_plan = dict(request.get("plan", {}))
    target_node_bank_size = max(
        int(rebuild_plan.get("target_node_bank_size", config.graph.node_bank_size)),
        config.graph.node_bank_size,
    )
    target_max_levels = max(
        int(rebuild_plan.get("target_max_levels", config.graph.max_levels)), config.graph.max_levels
    )

    current_active_nodes = (
        int((model.active_mask > 0.5).sum().item()) if hasattr(model, "active_mask") else 0
    )
    if (
        proposal.action in {"add_node", "push_node"}
        and current_active_nodes >= config.graph.max_nodes
    ):
        return (
            model,
            optimizer,
            scheduler,
            scaler,
            {
                "type": "model_rebuild_skipped",
                "action": proposal.action,
                "reason": "active_node_count_reached_max_nodes",
            },
        )

    old_graph_config = deepcopy(config.graph)
    snapshot = model.snapshot_growth_state()
    new_graph_config = replace(
        config.graph,
        node_bank_size=target_node_bank_size,
        max_levels=target_max_levels,
        max_nodes=config.graph.max_nodes,
        test_level_limits=[target_max_levels],
    )
    config.graph = new_graph_config

    if class_counts is not None:
        rebuilt_model = build_holographic_multi_head_model(config, class_counts).to(device)
    else:
        rebuilt_model = build_holographic_model(config, num_classes).to(device)
    rebuilt_model.load_growth_state(snapshot)
    edit_result = rebuilt_model.apply_edit(proposal)
    if edit_result is None:
        config.graph = old_graph_config
        return (
            model,
            optimizer,
            scheduler,
            scaler,
            {"type": "model_rebuild_failed", "reason": "rebuilt_model_could_not_apply_edit"},
        )

    if (
        config.train.compile
        and _COMPILE_AVAILABLE
        and getattr(rebuilt_model, "supports_compile", True)
    ):
        rebuilt_model = torch.compile(rebuilt_model, dynamic=True)

    rebuilt_optimizer = _build_optimizer(rebuilt_model, config.train)
    _transfer_optimizer_state(model, rebuilt_model, optimizer, rebuilt_optimizer)
    edit_node_id = str(edit_result.get("node_id", ""))
    if edit_node_id:
        _reset_node_optimizer_state(rebuilt_model, rebuilt_optimizer, edit_node_id)

    rebuilt_scheduler = None
    if scheduler is not None:
        rebuilt_scheduler = _build_scheduler(rebuilt_optimizer, config.train)
        if rebuilt_scheduler is not None:
            rebuilt_scheduler.load_state_dict(scheduler.state_dict())

    rebuilt_scaler = (
        torch.GradScaler(device=device.type, enabled=amp_enabled) if device.type == "cuda" else None
    )
    if rebuilt_scaler is not None and scaler is not None:
        rebuilt_scaler.load_state_dict(scaler.state_dict())

    controller.model = rebuilt_model
    if proposal.action == "add_node":
        controller.state.grow_events += 1
        controller.state.add_events_epoch += 1
    elif proposal.action == "push_node":
        controller.state.grow_events += 1
        controller.state.push_events_epoch += 1
    elif proposal.action == "prune_node":
        controller.state.drop_events += 1
        controller.state.prune_events_epoch += 1
    elif proposal.action == "pull_node":
        controller.state.drop_events += 1
        controller.state.pull_events_epoch += 1
    elif proposal.action == "split_group":
        controller.state.split_events += 1
        controller.state.split_events_epoch += 1
    elif proposal.action == "merge_groups":
        controller.state.merge_events += 1
        controller.state.merge_events_epoch += 1

    rebuild_event = {
        "type": "model_rebuilt",
        "action": proposal.action,
        "group_id": proposal.group_id,
        "reason": proposal.reason,
        "old_node_bank_size": old_graph_config.node_bank_size,
        "new_node_bank_size": new_graph_config.node_bank_size,
        **edit_result,
    }
    if "batch" in request:
        rebuild_event["batch"] = request["batch"]
    return rebuilt_model, rebuilt_optimizer, rebuilt_scheduler, rebuilt_scaler, rebuild_event


def _load_warm_start(
    model: nn.Module,
    checkpoint_path: str,
    run_paths: RunPaths,
    device: torch.device,
) -> None:
    # Best-effort weight transfer from a prior checkpoint — shape-matched keys only.
    ckpt_path = Path(checkpoint_path)
    if not ckpt_path.exists():
        log_event(
            run_paths,
            {"time": now_iso(), "type": "warm_start_skipped", "reason": "checkpoint_not_found"},
        )
        return
    checkpoint = torch.load(ckpt_path, map_location=device, weights_only=True)
    saved_state: dict = checkpoint.get("model_state", checkpoint.get("model_state_dict", checkpoint))
    current_state = model.state_dict()
    loaded_keys: list[str] = []
    skipped_keys: list[str] = []
    matched: dict[str, torch.Tensor] = {}
    for key, param in saved_state.items():
        if key in current_state and current_state[key].shape == param.shape:
            matched[key] = param
            loaded_keys.append(key)
        else:
            skipped_keys.append(key)
    current_state.update(matched)
    model.load_state_dict(current_state, strict=False)
    log_event(
        run_paths,
        {
            "time": now_iso(),
            "type": "warm_start_loaded",
            "checkpoint": checkpoint_path,
            "loaded_keys": len(loaded_keys),
            "skipped_keys": len(skipped_keys),
        },
    )


def _linear_slope(values: list[float]) -> float:
    # Least-squares slope of a value sequence. Positive = improving.
    n = len(values)
    if n < 2:
        return 0.0
    x_mean = (n - 1) / 2.0
    y_mean = sum(values) / n
    numerator = sum((i - x_mean) * (v - y_mean) for i, v in enumerate(values))
    denominator = sum((i - x_mean) ** 2 for i in range(n))
    if denominator == 0.0:
        return 0.0
    return numerator / denominator


def train_experiment(config: ExperimentConfig) -> TrainingResult:
    """Run a full training experiment and return paths and summary.

    Identical to the sibling project's train_experiment except:
    - Uses build_holographic_model / build_holographic_multi_head_model.
    - Logs encoder_mode and holo_dim into the summary and run snapshot.

    Args:
        config: full experiment config — holographic.enabled selects the mode.

    Returns:
        TrainingResult with run artifact paths and the final summary dict.
    """
    seed_everything(config.seed)
    if hasattr(torch, "set_float32_matmul_precision"):
        torch.set_float32_matmul_precision("high")

    device = resolve_device(config.device)
    pin_memory = device.type == "cuda"

    # Encoder mode label — logged into summary and snapshot for reporting.
    encoder_mode = "holographic" if config.holographic.enabled else "baseline"
    holo_dim = config.holographic.dim if config.holographic.enabled else 0

    co_mode = bool(config.data.co_datasets)
    if co_mode:
        # Preflight guard (CLEAN/ADAPTIVE): verify every co-training dataset is present
        # before any loader is built. Missing datasets are auto-fetched when possible;
        # otherwise silently removed from the active list and logged clearly. Training
        # proceeds with whatever is confirmed available -- zero datasets raises ValueError.
        # Intention: build_co_dataloaders never receives a dataset name that isn't on disk.
        _guard_report = resolve_co_datasets(
            co_datasets=config.data.co_datasets,
            root=config.data.root,
            auto_download=True,
        )
        for _line in _guard_report.summary_lines():
            print(f"[data_guard] {_line}", flush=True)
        if _guard_report.any_dropped:
            # Replace config's co_datasets with the confirmed-available subset only.
            # Intention: downstream code (build_co_dataloaders, multi-head model build)
            # works only with datasets that are verified present -- no partial states.
            config = replace(
                config,
                data=replace(config.data, co_datasets=_guard_report.resolved_datasets),
            )
        train_loader, val_loader, test_loader, dataset_specs = build_co_dataloaders(
            config.data, config.seed, pin_memory
        )
        dataset_spec = dataset_specs[0]
        class_counts = [spec.num_classes for spec in dataset_specs]
        model = build_holographic_multi_head_model(config, class_counts).to(device)
        criterions = [
            nn.CrossEntropyLoss(label_smoothing=config.train.label_smoothing) for _ in dataset_specs
        ]
    else:
        # Preflight guard (CLEAN): verify the primary dataset is present before building
        # the loader. Attempts auto-download if missing. Raises ValueError if unavailable.
        # Intention: the trainer never silently crashes mid-epoch on a missing dataset.
        _guard_report = resolve_primary_dataset(
            dataset=config.data.dataset,
            root=config.data.root,
            auto_download=True,
        )
        for _line in _guard_report.summary_lines():
            print(f"[data_guard] {_line}", flush=True)
        train_loader, val_loader, test_loader, dataset_spec = build_dataloaders(
            config.data, config.seed, pin_memory
        )
        model = build_holographic_model(config, dataset_spec.num_classes).to(device)
        criterions = [nn.CrossEntropyLoss(label_smoothing=config.train.label_smoothing)]

    if (
        config.train.compile
        and _COMPILE_AVAILABLE
        and getattr(model, "supports_compile", True)
    ):
        model = torch.compile(model, dynamic=True)

    optimizer = _build_optimizer(model, config.train)
    scheduler = _build_scheduler(optimizer, config.train)
    criterion = criterions[0]
    amp_enabled = config.train.amp and device.type == "cuda"
    scaler = (
        torch.GradScaler(device=device.type, enabled=amp_enabled) if device.type == "cuda" else None
    )
    controller = build_adaptive_controller(config, model)

    run_paths = create_run_paths(config.output.root, config.experiment_name)
    initialize_run(run_paths, config)

    warm_ckpt_path = config.train.warm_start_checkpoint
    if warm_ckpt_path:
        _load_warm_start(model, warm_ckpt_path, run_paths, device)
    else:
        log_event(
            run_paths,
            {
                "time": now_iso(),
                "type": "fresh_model_initialized",
                "seed": config.seed,
                "encoder_mode": encoder_mode,
                "holo_dim": holo_dim,
                "message": f"Training started from newly initialized weights ({encoder_mode} encoder).",
            },
        )

    log_events(run_paths, controller.startup_events())

    parameter_count = count_parameters(model)
    forward_flops_per_sample = estimate_forward_flops(
        model, (1, 3, dataset_spec.image_size, dataset_spec.image_size), device
    )

    best_epoch = 0
    best_val_accuracy = float("-inf")
    best_bundle: dict[str, Any] | None = None
    training_start = perf_counter()

    _early_stop_patience = max(15, config.train.epochs // 4)
    _early_stop_min_delta = 0.0001
    _early_stop_counter = 0
    _early_stopped = False

    _stall_history: deque[float] = deque(maxlen=40)
    _stall_window_min = 20
    _stall_slope_threshold = 0.0
    _stall_confirm_needed = 5
    _stall_counter = 0

    _viability_num_classes = min(class_counts) if co_mode else dataset_spec.num_classes
    _viability_floor = 1.0 / max(_viability_num_classes, 1)
    _viability_warmup = max(10, config.train.epochs // 10)
    _viability_checked = False
    epoch = 0
    _last_val_metrics: dict[str, float] = {"loss": 1.0, "accuracy": 0.0}
    _adapt_state: dict[str, Any] = {"model": model, "optimizer": optimizer, "scaler": scaler}

    def _batch_adapt_callback(running_train_metrics: dict[str, float]) -> None:
        nonlocal model, optimizer, scheduler, scaler, parameter_count, forward_flops_per_sample
        batch_events = controller.end_of_batch_events(running_train_metrics, _last_val_metrics)
        _reset_optimizer_state_for_edit_events(model, optimizer, batch_events)
        log_events(run_paths, batch_events)
        rebuild_request = (
            controller.consume_rebuild_request()
            if hasattr(controller, "consume_rebuild_request")
            else None
        )
        if rebuild_request is not None:
            model, optimizer, scheduler, scaler, rebuild_event = _apply_external_rebuild(
                config=config,
                model=model,
                optimizer=optimizer,
                scheduler=scheduler,
                scaler=scaler,
                controller=controller,
                request=rebuild_request,
                num_classes=max(class_counts) if co_mode else dataset_spec.num_classes,
                device=device,
                amp_enabled=amp_enabled,
                class_counts=class_counts if co_mode else None,
            )


def run_paired_experiment(config: ExperimentConfig) -> tuple[TrainingResult, TrainingResult]:
    """Run baseline then holographic under identical conditions and report both.

    Forces holographic.enabled=False for phase 1 and =True for phase 2 regardless
    of what the config file says. Seed, data split, graph topology, optimizer, and
    scheduler are identical between phases so any accuracy difference is attributable
    solely to the encoder — not to training dynamics.

    Stdout is tagged with [baseline] and [holographic] per-epoch lines so the GUI
    progress bar and live charts can track both phases as they run.

    Intention: the whole point of this project is the holographic vs baseline
    comparison. Running both should be the default behaviour when you press
    Launch Training — not a manual choice of which config to select.
    """
    import re as _re

    # Derive a clean base name by stripping any existing mode marker so the
    # output run dirs are named baseline-<dataset> and holographic-<dataset>
    # regardless of which config file was selected.
    clean = _re.sub(r"(?i)(holographic|baseline)[-_]?", "", config.experiment_name).strip("-_")
    if not clean:
        clean = "experiment"
    baseline_name = f"baseline-{clean}"
    holo_name = f"holographic-{clean}"

    baseline_config = replace(
        config,
        holographic=replace(config.holographic, enabled=False),
        experiment_name=baseline_name,
    )
    holo_config = replace(
        config,
        holographic=replace(config.holographic, enabled=True),
        experiment_name=holo_name,
    )

    # ---- Phase 1: baseline -----------------------------------------------
    print("[comparison] Phase 1/2 — BASELINE encoder", flush=True)
    baseline_result = train_experiment(baseline_config)

    # ---- Phase 2: holographic --------------------------------------------
    print("[comparison] Phase 2/2 — HOLOGRAPHIC encoder", flush=True)
    holo_result = train_experiment(holo_config)

    # ---- Summary ---------------------------------------------------------
    b_acc = baseline_result.summary.get("best_val_accuracy", 0.0)
    h_acc = holo_result.summary.get("best_val_accuracy", 0.0)
    delta = h_acc - b_acc
    sign = "+" if delta >= 0 else ""
    print(
        f"[comparison] Complete.  baseline={b_acc * 100:.2f}%"
        f"  holographic={h_acc * 100:.2f}%"
        f"  Δ={sign}{delta * 100:.2f} pp",
        flush=True,
    )
    return baseline_result, holo_result
