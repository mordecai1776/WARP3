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
from adaptive_layers.config import ExperimentConfig, TrainConfig
from adaptive_layers.data import build_co_dataloaders, build_dataloaders
from adaptive_layers.flops import estimate_forward_flops
from adaptive_layers.model import build_model, build_multi_head_model
from adaptive_layers.reports import (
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
from adaptive_layers.utils import count_parameters, now_iso, resolve_device, seed_everything


def _torch_compile_available() -> bool:
    # Check compile availability by attribute only — do NOT run a compiled model
    # at import time. Intention: the previous probe (compiling + running a tiny
    # model at module load) hangs on Windows when triton is absent. torch.compile
    # blocks for 60+ seconds waiting for a backend that never fully responds, so
    # training startup freezes silently. Attribute existence is sufficient to gate
    # the feature; runtime failures will surface as visible exceptions, not hangs.
    return hasattr(torch, "compile")


_COMPILE_AVAILABLE: bool = _torch_compile_available()


@dataclass(frozen=True, slots=True)
class TrainingResult:
    paths: RunPaths
    summary: dict[str, Any]


def _build_optimizer(model: nn.Module, config: TrainConfig) -> Optimizer:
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
        # Pick up any mid-epoch rebuild that the batch callback applied.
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
    """Training/evaluation epoch for co-training (MultiHeadWrapper).

    Each batch carries tagged targets: (label_tensor, dataset_index_tensor).
    Samples are grouped by dataset index; each group is forwarded through the
    corresponding head, and the per-dataset losses are averaged to form the
    total loss.  Accuracy is reported as the macro-average across datasets.
    """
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
        # Pick up any mid-epoch rebuild that the batch callback applied.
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
            # Accumulate loss across all dataset heads present in this batch.
            head_losses: list[torch.Tensor] = []
            correct = 0
            n = 0
            unique_indices = ds_indices.unique()
            for ds_idx in unique_indices:
                mask = ds_indices == ds_idx
                sub_inputs = inputs[mask]
                sub_labels = labels[mask]
                logits = model(sub_inputs, int(ds_idx.item()))
                head_losses.append(criterions[int(ds_idx.item())](logits, sub_labels))
                correct += (logits.argmax(dim=1) == sub_labels).sum().item()
                n += sub_labels.size(0)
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
    torch.save(
        {
            "epoch": epoch,
            "model_state": model.state_dict(),
            "optimizer_state": optimizer.state_dict(),
            "best_val_accuracy": best_val_accuracy,
            "config": {
                "experiment_name": config.experiment_name,
                "dataset": config.data.dataset,
            },
        },
        path,
    )


def _active_parameter_count(model: nn.Module, fallback: int) -> int:
    if hasattr(model, "active_parameter_count"):
        return int(model.active_parameter_count())
    return fallback


def _copy_tensor_overlap(target: torch.Tensor, source: torch.Tensor) -> torch.Tensor:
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
    try:
        level_part, node_part = node_id.split("_", maxsplit=1)
        return int(level_part[1:]), int(node_part[1:])
    except (IndexError, ValueError):
        return None


def _zero_optimizer_state_slice(
    optimizer: Optimizer, parameter: torch.nn.Parameter, item: object
) -> None:
    state = optimizer.state.get(parameter)
    if not state:
        return
    for value in state.values():
        if torch.is_tensor(value) and value.shape == parameter.shape:
            value[item].zero_()


def _reset_node_optimizer_state(
    model: nn.Module, optimizer: Optimizer, node_id: str
) -> None:
    parsed = _parse_graph_node_id(node_id)
    if parsed is None:
        return
    level, node_index = parsed
    backbone = getattr(model, "backbone", model)
    node_bank_size = int(getattr(backbone, "node_bank_size", 0))
    if node_bank_size <= 0:
        return

    named_parameters = dict(model.named_parameters())

    def _find_parameter(suffix: str) -> torch.nn.Parameter | None:
        for name, parameter in named_parameters.items():
            if name == suffix or name.endswith(f".{suffix}"):
                return parameter
        return None

    if level == 0:
        weight = _find_parameter("level_zero.weight")
        bias = _find_parameter("level_zero.bias")
        if weight is not None and node_index < weight.shape[0]:
            _zero_optimizer_state_slice(optimizer, weight, node_index)
        if bias is not None and node_index < bias.shape[0]:
            _zero_optimizer_state_slice(optimizer, bias, node_index)
    else:
        weight = _find_parameter(f"level_weights.{level - 1}")
        bias = _find_parameter(f"level_biases.{level - 1}")
        if weight is not None and node_index < weight.shape[0]:
            _zero_optimizer_state_slice(optimizer, weight, node_index)
        if bias is not None and node_index < bias.shape[0]:
            _zero_optimizer_state_slice(optimizer, bias, node_index)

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
        _zero_optimizer_state_slice(optimizer, parameter, (slice(None), output_column))


def _zero_node_weights(model: nn.Module, node_id: str) -> None:
    """Zero the weight rows for a node slot so retired/recycled slots start clean.

    Symmetric with _reset_node_optimizer_state: that clears optimizer momentum;
    this clears the weight tensor itself so re-activated slots don't inherit stale
    weights from their previous occupant.
    """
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

    # Also zero the classifier/head output column for this node slot.
    # _reset_node_optimizer_state zeros the optimizer state for this column;
    # _zero_node_weights must also zero the weight itself so recycled slots
    # don't inherit stale classification contributions from their prior occupant.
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
# WARP2's Eye: the live painter had 93 of 165 nodes dead and drew only grey.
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
    for event in events:
        action = event.get("action", "")
        node_id = str(event.get("node_id", ""))
        # New activations: zero optimizer state so momentum doesn't carry old history.
        if action in {"add_node", "push_node"} and node_id:
            _reset_node_optimizer_state(model, optimizer, node_id)
            _silence_node_output(model, node_id)
        # Retired nodes (prune/pull/reallocation): zero weights so the bank slot
        # is clean for future reactivation.  Optimizer state for the retired node
        # is effectively dead (it won't be stepped again until reactivated).
        retired_id = str(event.get("retired_node_id", ""))
        if retired_id:
            _zero_node_weights(model, retired_id)
            _reset_node_optimizer_state(model, optimizer, retired_id)


def _capture_model_bundle(model: nn.Module, config: ExperimentConfig) -> dict[str, Any]:
    if hasattr(model, "snapshot_growth_state"):
        bundle: dict[str, Any] = {
            "kind": "growth",
            "graph_config": deepcopy(config.graph),
            "snapshot": model.snapshot_growth_state(),
        }
        if hasattr(model, "heads"):
            bundle["head_state_dicts"] = [
                deepcopy(head.state_dict())
                for head in model.heads  # type: ignore[union-attr]
            ]
        return bundle
    return {
        "kind": "static",
        "state_dict": deepcopy(model.state_dict()),
    }


def _restore_best_model_bundle(
    model: nn.Module,
    bundle: dict[str, Any],
    config: ExperimentConfig,
    num_classes: int,
    device: torch.device,
    class_counts: list[int] | None = None,
) -> nn.Module:
    if bundle.get("kind") == "growth":
        graph_config = deepcopy(bundle["graph_config"])
        if class_counts is not None:
            restored_model = build_multi_head_model(
                config.model,
                class_counts,
                graph_config=graph_config,
                grouping_config=config.grouping,
            ).to(device)
        else:
            restored_model = build_model(
                config.model,
                num_classes,
                graph_config=graph_config,
                grouping_config=config.grouping,
            ).to(device)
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
    if not hasattr(model, "snapshot_growth_state") or not hasattr(model, "load_growth_state"):
        return (
            model,
            optimizer,
            scheduler,
            scaler,
            {
                "type": "model_rebuild_skipped",
                "reason": "model_does_not_support_external_rebuild",
            },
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
                "group_id": proposal.group_id,
                "reason": "active_node_count_reached_max_nodes",
                "target_node_bank_size": target_node_bank_size,
                "target_max_levels": target_max_levels,
                "active_nodes": current_active_nodes,
                "max_nodes": config.graph.max_nodes,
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
        rebuilt_model = build_multi_head_model(
            config.model,
            class_counts,
            graph_config=new_graph_config,
            grouping_config=config.grouping,
        ).to(device)
    else:
        rebuilt_model = build_model(
            config.model,
            num_classes,
            graph_config=new_graph_config,
            grouping_config=config.grouping,
        ).to(device)
    rebuilt_model.load_growth_state(snapshot)
    edit_result = rebuilt_model.apply_edit(proposal)
    if edit_result is None:
        config.graph = old_graph_config
        return (
            model,
            optimizer,
            scheduler,
            scaler,
            {
                "type": "model_rebuild_failed",
                "action": proposal.action,
                "group_id": proposal.group_id,
                "reason": "rebuilt_model_could_not_apply_edit",
            },
        )

    # Re-compile the rebuilt model if compilation was active on the old model.
    # _apply_external_rebuild returns a fresh nn.Module — it's never been through
    # torch.compile.  Without this, every rebuild drops the model back to eager
    # mode for the rest of the trial.  dynamic=True is required for the same
    # reason as the initial compile: active-node index tensors are variable-size.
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
        "old_max_levels": old_graph_config.max_levels,
        "new_max_levels": new_graph_config.max_levels,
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
    """Best-effort weight transfer from a prior checkpoint.

    Loads only the keys whose shapes match the current model, skipping the
    rest.  This is intentionally lenient so that trials with different
    architectures (e.g. different node_bank_size) still benefit from
    whatever weights do overlap.
    """
    ckpt_path = Path(checkpoint_path)
    if not ckpt_path.exists():
        log_event(
            run_paths,
            {
                "time": now_iso(),
                "type": "warm_start_skipped",
                "reason": "checkpoint_not_found",
                "path": checkpoint_path,
            },
        )
        return
    checkpoint = torch.load(ckpt_path, map_location=device, weights_only=True)
    saved_state: dict = checkpoint.get(
        "model_state",
        checkpoint.get("model_state_dict", checkpoint),
    )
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
    """Return the least-squares slope of a sequence of values.

    Positive → improving, zero/negative → stalled or declining.
    Works with pure Python — no numpy required.
    """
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
    seed_everything(config.seed)
    if hasattr(torch, "set_float32_matmul_precision"):
        torch.set_float32_matmul_precision("high")

    device = resolve_device(config.device)
    pin_memory = device.type == "cuda"

    # ------------------------------------------------------------------ #
    # Dataset loading — single-dataset or co-training                      #
    # ------------------------------------------------------------------ #
    co_mode = bool(config.data.co_datasets)
    if co_mode:
        train_loader, val_loader, test_loader, dataset_specs = build_co_dataloaders(
            config.data, config.seed, pin_memory
        )
        # Representative spec for image size / flops estimates (all share 32×32)
        dataset_spec = dataset_specs[0]
        class_counts = [spec.num_classes for spec in dataset_specs]
        model = build_multi_head_model(
            config.model,
            class_counts,
            graph_config=config.graph,
            grouping_config=config.grouping,
        ).to(device)
        criterions = [
            nn.CrossEntropyLoss(label_smoothing=config.train.label_smoothing) for _ in dataset_specs
        ]
    else:
        train_loader, val_loader, test_loader, dataset_spec = build_dataloaders(
            config.data, config.seed, pin_memory
        )
        model = build_model(
            config.model,
            dataset_spec.num_classes,
            graph_config=config.graph,
            grouping_config=config.grouping,
        ).to(device)
        criterions = [nn.CrossEntropyLoss(label_smoothing=config.train.label_smoothing)]
    if (
        config.train.compile
        and _COMPILE_AVAILABLE
        and getattr(model, "supports_compile", True)
    ):
        # dynamic=True: treats tensor sizes as symbolic so the active-node index
        # tensors produced by torch.where(active_mask) don't cause retracing each
        # time the mask changes after an edit event.  Static models (full_block,
        # SmallResNet) are unaffected — dynamic=True adds no overhead when shapes
        # are in practice constant.
        model = torch.compile(model, dynamic=True)

    optimizer = _build_optimizer(model, config.train)
    scheduler = _build_scheduler(optimizer, config.train)
    # criterions built above; use criterions[0] as the single-dataset criterion alias.
    criterion = criterions[0]
    amp_enabled = config.train.amp and device.type == "cuda"
    scaler = (
        torch.GradScaler(device=device.type, enabled=amp_enabled) if device.type == "cuda" else None
    )
    controller = build_adaptive_controller(config, model)

    run_paths = create_run_paths(config.output.root, config.experiment_name)
    initialize_run(run_paths, config)

    # Warm start: load weights from the best prior checkpoint of the same family (if provided).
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
                "warm_start_checkpoint": "",
                "message": "Training started from newly initialized weights.",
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
    # ── Patience-based early stopping ────────────────────────────────────────
    # Halt if val_accuracy hasn't improved by more than min_delta for patience
    # epochs.  Patience is more generous than before so that slow learners are
    # not cut off prematurely.
    _early_stop_patience = max(15, config.train.epochs // 4)
    _early_stop_min_delta = 0.0001  # even a 0.01% gain resets the counter
    _early_stop_counter = 0
    _early_stopped = False
    # ── Trend-based stall detection ──────────────────────────────────────────
    # A second, independent stop condition: if the linear slope of the last
    # _stall_window val-accuracy readings is ≤ 0 for _stall_confirm consecutive
    # epoch checks, the model has demonstrably zero upward trajectory and is
    # stopped.  A model gaining even 0.00001 accuracy per epoch will eventually
    # show a positive slope, so this is genuinely loose for very slow learners.
    _stall_history: deque[float] = deque(maxlen=40)
    _stall_window_min = 20        # need at least this many points before checking
    _stall_slope_threshold = 0.0  # slope must be > this to avoid counting as stall
    _stall_confirm_needed = 5     # consecutive stall detections required to stop
    _stall_counter = 0
    # ── Viability floor check ─────────────────────────────────────────────────
    # After a short warmup, if val_accuracy is still at or below random-chance
    # baseline the model is completely failing to learn.  Stop immediately
    # rather than running the full patience window (which can be 25-40 epochs).
    # For co-training, use the hardest dataset (min class count) as the floor.
    _viability_num_classes = min(class_counts) if co_mode else dataset_spec.num_classes
    _viability_floor = 1.0 / max(_viability_num_classes, 1)
    _viability_warmup = max(10, config.train.epochs // 10)
    _viability_checked = False
    epoch = 0  # tracks final epoch; stays 0 if epochs=0
    # Stale val metrics used by the batch-level adaptation callback.
    # Updated to the real val metrics at the end of each epoch.
    _last_val_metrics: dict[str, float] = {"loss": 1.0, "accuracy": 0.0}

    _adapt_state: dict[str, Any] = {"model": model, "optimizer": optimizer, "scaler": scaler}

    def _batch_adapt_callback(running_train_metrics: dict[str, float]) -> None:
        """Fire the adaptive controller and apply any rebuild after each training batch."""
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
            log_event(run_paths, {"time": now_iso(), "epoch": epoch, **rebuild_event})
            parameter_count = count_parameters(model)
            forward_flops_per_sample = estimate_forward_flops(
                model, (1, 3, dataset_spec.image_size, dataset_spec.image_size), device
            )
            _adapt_state["model"] = model
            _adapt_state["optimizer"] = optimizer
            _adapt_state["scaler"] = scaler

    training_batch_callback = (
        _batch_adapt_callback
        if config.adaptive.enabled and hasattr(controller, "consume_rebuild_request")
        else None
    )

    for epoch in range(1, config.train.epochs + 1):
        epoch_start = perf_counter()
        # Keep _adapt_state current at the start of each epoch (rebuilds may have
        # happened at the end of the previous epoch via end_of_epoch_events).
        _adapt_state["model"] = model
        _adapt_state["optimizer"] = optimizer
        _adapt_state["scaler"] = scaler

        if co_mode:
            train_metrics = _run_co_epoch(
                model=model,
                loader=train_loader,
                criterions=criterions,
                optimizer=optimizer,
                device=device,
                amp_enabled=amp_enabled,
                scaler=scaler,
                run_paths=run_paths,
                epoch=epoch,
                phase="train",
                batch_callback=training_batch_callback,
                adapt_state=_adapt_state,
            )
            # Sync after train in case mid-epoch rebuild happened.
            model = _adapt_state["model"]
            optimizer = _adapt_state["optimizer"]
            scaler = _adapt_state["scaler"]
            val_metrics = _run_co_epoch(
                model=model,
                loader=val_loader,
                criterions=criterions,
                optimizer=None,
                device=device,
                amp_enabled=False,
                scaler=None,
                run_paths=None,
                epoch=epoch,
                phase="validation",
            )
        else:
            train_metrics = _run_epoch(
                model=model,
                loader=train_loader,
                criterion=criterion,
                optimizer=optimizer,
                device=device,
                amp_enabled=amp_enabled,
                scaler=scaler,
                run_paths=run_paths,
                epoch=epoch,
                phase="train",
                batch_callback=training_batch_callback,
                adapt_state=_adapt_state,
            )
            # Sync after train in case mid-epoch rebuild happened.
            model = _adapt_state["model"]
            optimizer = _adapt_state["optimizer"]
            scaler = _adapt_state["scaler"]
            val_metrics = _run_epoch(
                model=model,
                loader=val_loader,
                criterion=criterion,
                optimizer=None,
                device=device,
                amp_enabled=False,
                scaler=None,
                run_paths=None,
                epoch=epoch,
                phase="validation",
            )
        _last_val_metrics = val_metrics

        # ── Viability floor check ─────────────────────────────────────────────
        # Single one-shot check after the warmup window: if the model is still
        # at or below random-chance accuracy it has no learning signal and we
        # stop immediately, logging the reason for the analysis system to see.
        if not _viability_checked and epoch >= _viability_warmup:
            _viability_checked = True
            if val_metrics["accuracy"] <= _viability_floor:
                log_event(
                    run_paths,
                    {
                        "time": now_iso(),
                        "type": "early_stopped",
                        "epoch": epoch,
                        "best_val_accuracy": best_val_accuracy,
                        "val_accuracy": val_metrics["accuracy"],
                        "viability_floor": round(_viability_floor, 4),
                        "num_classes": _viability_num_classes,
                        "reason": "below_minimum_viable_accuracy",
                    },
                )
                _early_stopped = True
                break

        if scheduler is not None:
            scheduler.step()

        if val_metrics["accuracy"] >= best_val_accuracy + _early_stop_min_delta:
            best_val_accuracy = val_metrics["accuracy"]
            best_epoch = epoch
            best_bundle = _capture_model_bundle(model, config)
            _early_stop_counter = 0
            _save_checkpoint(
                run_paths.best_checkpoint_path, model, optimizer, epoch, best_val_accuracy, config
            )
            log_event(
                run_paths,
                {
                    "time": now_iso(),
                    "type": "checkpoint_saved",
                    "epoch": epoch,
                    "path": str(run_paths.best_checkpoint_path),
                    "reason": "best_validation_accuracy",
                },
            )
        elif val_metrics["accuracy"] > best_val_accuracy:
            # Small improvement (below min_delta) — update best but don't reset patience
            best_val_accuracy = val_metrics["accuracy"]
            best_epoch = epoch
            best_bundle = _capture_model_bundle(model, config)
            _save_checkpoint(
                run_paths.best_checkpoint_path, model, optimizer, epoch, best_val_accuracy, config
            )
            log_event(
                run_paths,
                {
                    "time": now_iso(),
                    "type": "checkpoint_saved",
                    "epoch": epoch,
                    "path": str(run_paths.best_checkpoint_path),
                    "reason": "marginal_improvement",
                },
            )
            _early_stop_counter += 1
        else:
            _early_stop_counter += 1

        if _early_stop_counter >= _early_stop_patience:
            log_event(
                run_paths,
                {
                    "time": now_iso(),
                    "type": "early_stopped",
                    "epoch": epoch,
                    "best_epoch": best_epoch,
                    "best_val_accuracy": best_val_accuracy,
                    "patience": _early_stop_patience,
                    "reason": "validation_accuracy_flatlined",
                },
            )
            _early_stopped = True
            break

        # ── Trend-based stall check ───────────────────────────────────────
        # Record this epoch's val accuracy and test whether the model has
        # a zero-or-negative slope over the rolling window.  We need
        # _stall_window_min points before the slope is meaningful, and
        # _stall_confirm_needed consecutive non-positive readings before
        # we actually stop — so a slow but genuine improver will always
        # have at least one positive-slope epoch that resets the counter.
        _stall_history.append(val_metrics["accuracy"])
        if len(_stall_history) >= _stall_window_min:
            _slope = _linear_slope(list(_stall_history))
            if _slope <= _stall_slope_threshold:
                _stall_counter += 1
            else:
                _stall_counter = 0
            if _stall_counter >= _stall_confirm_needed:
                log_event(
                    run_paths,
                    {
                        "time": now_iso(),
                        "type": "early_stopped",
                        "epoch": epoch,
                        "best_epoch": best_epoch,
                        "best_val_accuracy": best_val_accuracy,
                        "stall_slope": round(_slope, 8),
                        "stall_window": len(_stall_history),
                        "stall_confirmations": _stall_counter,
                        "reason": "zero_upward_trend_confirmed",
                    },
                )
                _early_stopped = True
                break

        _save_checkpoint(
            run_paths.checkpoints_dir / f"epoch-{epoch:03d}.pt",
            model,
            optimizer,
            epoch,
            best_val_accuracy,
            config,
        )

        epoch_events = controller.end_of_epoch_events(epoch, train_metrics, val_metrics)
        _reset_optimizer_state_for_edit_events(model, optimizer, epoch_events)
        log_events(run_paths, epoch_events)

        # Extract quality snapshot from epoch events — a single dict that carries
        # quality_score, groups_per_level, quality_critical, etc.
        _quality_snap = next(
            (ev for ev in epoch_events if ev.get("type") == "quality_snapshot"), None
        )

        # Aggregate per-level pressure, growth balance, and suppression from epoch events.
        _pressure_by_level: dict[str, list[float]] = {}
        _grow_signals = 0
        _prune_signals = 0
        _epoch_suppressed = 0
        for _ev in epoch_events:
            if _ev.get("type") == "group_signal":
                _lv = str(int(_ev.get("level", 0)))
                _np = float(_ev.get("net_pressure", 0.0))
                _pressure_by_level.setdefault(_lv, []).append(abs(_np))
                if _np > 0:
                    _grow_signals += 1
                elif _np < 0:
                    _prune_signals += 1
            elif _ev.get("type") == "growth_suppressed":
                _epoch_suppressed += 1
        _total_signals = max(_grow_signals + _prune_signals, 1)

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
            log_event(
                run_paths,
                {
                    "time": now_iso(),
                    "epoch": epoch,
                    **rebuild_event,
                },
            )
            parameter_count = count_parameters(model)
            forward_flops_per_sample = estimate_forward_flops(
                model,
                (1, 3, dataset_spec.image_size, dataset_spec.image_size),
                device,
            )

        epoch_seconds = perf_counter() - epoch_start
        active_parameter_count = _active_parameter_count(model, parameter_count)
        metric_payload = {
            "time": now_iso(),
            "epoch": epoch,
            "train_loss": train_metrics["loss"],
            "train_accuracy": train_metrics["accuracy"],
            "val_loss": val_metrics["loss"],
            "val_accuracy": val_metrics["accuracy"],
            "learning_rate": optimizer.param_groups[0]["lr"],
            "epoch_seconds": epoch_seconds,
            "parameter_count": parameter_count,
            "active_parameter_count": active_parameter_count,
            "forward_flops_per_sample": forward_flops_per_sample,
            "train_flops_estimate": int(forward_flops_per_sample * len(train_loader.dataset) * 3),
            "validation_flops_estimate": int(forward_flops_per_sample * len(val_loader.dataset)),
            "grow_events": controller.state.grow_events,
            "drop_events": controller.state.drop_events,
            "split_events": controller.state.split_events,
            "merge_events": controller.state.merge_events,
            "active_nodes": controller.state.active_nodes,
            "active_groups": controller.state.active_groups,
            "active_levels": controller.state.active_levels,
            # Per-epoch incremental action-type counts (how many edits of each kind this epoch).
            "add_events_epoch": controller.state.add_events_epoch,
            "push_events_epoch": controller.state.push_events_epoch,
            "prune_events_epoch": controller.state.prune_events_epoch,
            "pull_events_epoch": controller.state.pull_events_epoch,
            "merge_events_epoch": controller.state.merge_events_epoch,
            "split_events_epoch": controller.state.split_events_epoch,
            # Net pressure statistics for the epoch (from EMA-smoothed group signals).
            "max_net_pressure_epoch": controller.state.max_net_pressure_epoch,
            "mean_net_pressure_epoch": controller.state.mean_net_pressure_epoch,
            # Per-level node counts — shows which depth layers are active.
            "nodes_by_level": {
                str(lv): int((model.active_mask[lv] > 0.5).sum().item())
                for lv in range(model.max_levels)
            } if hasattr(model, "active_mask") and hasattr(model, "max_levels") else {},
            # Mean absolute net pressure per level — shows where the network is under tension.
            "pressure_by_level": {
                k: round(sum(v) / len(v), 4) for k, v in _pressure_by_level.items()
            },
            # Fraction of groups signalling expansion vs contraction this epoch.
            "grow_fraction": round(_grow_signals / _total_signals, 4),
            "prune_fraction": round(_prune_signals / _total_signals, 4),
            # Growth suppression events this epoch (bank capacity blocks).
            "growth_suppressed_epoch": _epoch_suppressed,
            # Growth quality: where the trial sits between smooth (ideal) and chaos trajectories.
            # Computed from smooth-line vs chaos-line triangulation; 1.0 = on the smooth line.
            "quality_score": _quality_snap.get("quality_score", 0.0) if _quality_snap else 0.0,
            "consolidation_quality": _quality_snap.get("consolidation_quality", 0.0) if _quality_snap else 0.0,
            "projection_quality": _quality_snap.get("projection_quality", 0.0) if _quality_snap else 0.0,
            "quality_trend": _quality_snap.get("quality_trend", 0.0) if _quality_snap else 0.0,
            # Per-level group counts — the gauge panel: how many groups at each depth.
            # All levels rising toward num_categories = healthy convergence.
            # Diverging gauges = structural problem at that specific scale.
            "groups_per_level": _quality_snap.get("groups_per_level", {}) if _quality_snap else {},
        }
        log_metric(run_paths, metric_payload)

        # ── Quality-critical early stopping ──────────────────────────────────
        # If the growth trajectory has been in critical-quality territory
        # (quality < 0.1 for 3+ consecutive epochs), this trial is locked on
        # the chaos line.  Stop it and free the compute for a better config.
        if (
            _quality_snap is not None
            and _quality_snap.get("quality_critical", False)
            and not _early_stopped
        ):
            log_event(
                run_paths,
                {
                    "time": now_iso(),
                    "type": "early_stopped",
                    "epoch": epoch,
                    "best_epoch": best_epoch,
                    "best_val_accuracy": best_val_accuracy,
                    "quality_score": _quality_snap.get("quality_score", 0.0),
                    "reason": "quality_critical_chaos_trajectory",
                },
            )
            _early_stopped = True
            break

    if best_bundle is not None:
        model = _restore_best_model_bundle(
            model=model,
            bundle=best_bundle,
            config=config,
            num_classes=max(class_counts) if co_mode else dataset_spec.num_classes,
            device=device,
            class_counts=class_counts if co_mode else None,
        )
        parameter_count = count_parameters(model)
        forward_flops_per_sample = estimate_forward_flops(
            model,
            (1, 3, dataset_spec.image_size, dataset_spec.image_size),
            device,
        )

    if co_mode:
        test_metrics = _run_co_epoch(
            model=model,
            loader=test_loader,
            criterions=criterions,
            optimizer=None,
            device=device,
            amp_enabled=False,
            scaler=None,
            run_paths=None,
            epoch=0,
            phase="test",
        )
    else:
        test_metrics = _run_epoch(
            model=model,
            loader=test_loader,
            criterion=criterion,
            optimizer=None,
            device=device,
            amp_enabled=False,
            scaler=None,
            run_paths=None,
            epoch=0,
            phase="test",
        )

    dataset_label = "+".join(config.data.co_datasets) if co_mode else config.data.dataset
    total_seconds = perf_counter() - training_start
    _total_suppressed_run = int(
        controller.state.growth_suppressed_count
        if hasattr(controller.state, "growth_suppressed_count")
        else 0
    )
    summary = {
        "experiment_name": config.experiment_name,
        "dataset": dataset_label,
        "co_training": co_mode,
        "device": str(device),
        "epochs": config.train.epochs,
        "epochs_run": epoch,
        "early_stopped": _early_stopped,
        "best_epoch": best_epoch,
        "best_val_accuracy": best_val_accuracy,
        "test_accuracy": test_metrics["accuracy"],
        "test_loss": test_metrics["loss"],
        "parameter_count": parameter_count,
        "active_parameter_count": _active_parameter_count(model, parameter_count),
        "forward_flops_per_sample": forward_flops_per_sample,
        "run_seconds": total_seconds,
        "adaptive_enabled": config.adaptive.enabled,
        "growth_suppressed_count": _total_suppressed_run,
        **controller.summary(),
    }

    log_event(
        run_paths,
        {
            "time": now_iso(),
            "type": "run_completed",
            "best_epoch": best_epoch,
            "best_val_accuracy": best_val_accuracy,
            "test_accuracy": test_metrics["accuracy"],
            "run_seconds": total_seconds,
        },
    )
    write_summary(run_paths, summary)
    write_report(run_paths, summary)
    return TrainingResult(paths=run_paths, summary=summary)
