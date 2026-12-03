# Path: APEX/UHE/src/uhe/trainer.py
#
# Used by: cli.py
# Uses:    model.py, loss.py, metrics.py, data/dataset.py, uhe/config.py,
#          primitives/noise.py,
#          adaptive_layers.adaptive (build_adaptive_controller)
#          adaptive_layers.config   (ExperimentConfig, AdaptiveConfig, GraphConfig)
#
# Description:
#   UHE training loop. Per epoch:
#     1. Rebuild the dataset (fresh generated samples, epoch-offset seed).
#     2. Run train + val epochs through the UHE model.
#     3. Log per-component loss and reconstruction metrics.
#     4. Save best-model checkpoint on improved val content_pct.
#     5. Apply adaptive controller events (node grow/prune) after each epoch.
#
# User intention:
#   The PopUpGraph backbone uses a LIVE GroupGraphAdaptiveController:
#     - end_of_batch_events fires after every training batch (core adaptation).
#     - end_of_epoch_events fires once per epoch after validation.
#     - External rebuilds (node-bank growth) are applied between batches.
#   Edit-event helpers (ported from adaptive_layers trainer) keep optimizer
#   momentum clean when nodes are activated or retired.

from __future__ import annotations

from uhe.loss import UHELoss
from uhe.model import UHEModel
from uhe.overseer import (
    OverseerSignal,
    apply_optimizer_adjustment,
    apply_training_shape_adjustment,
    live_overseer_adjustment,
    main_model_parameters,
)
import re

import json
import sys
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path

# Ensure adaptive_layers (local sibling project) is importable.
# Intention: UHE uses adaptive_layers as a local dependency, not a PyPI package.
# This path insert is idempotent -- no effect if already on sys.path.
_ADAPTIVE_SRC = Path(__file__).resolve().parents[3] / "adaptive_layers_by_attention" / "src"
if _ADAPTIVE_SRC.exists() and str(_ADAPTIVE_SRC) not in sys.path:
    sys.path.insert(0, str(_ADAPTIVE_SRC))
from copy import deepcopy
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Callable

import torch
from torch import nn
from torch.optim import SGD, AdamW, Optimizer
from torch.optim.lr_scheduler import CosineAnnealingLR, LRScheduler

from adaptive_layers.adaptive import build_adaptive_controller
from adaptive_layers.config import (
    AdaptiveConfig as _ALC_AdaptCfg,
    ExperimentConfig as _ALC_ExpCfg,
    GraphConfig as _ALC_GraphCfg,
)

from uhe.config import UHEConfig
from uhe.data.dataset import build_dataloaders
from uhe.io_utils import atomic_torch_save, atomic_write_json
from uhe.loss import LossComponents, UHELoss
from uhe.metrics import StreamingUHEMetrics, UHEMetrics
from uhe.model import UHEModel, build_uhe_model, rebuild_uhe_model
from uhe.overseer import (
    OverseerSignal,
    apply_optimizer_adjustment,
    apply_training_shape_adjustment,
    live_overseer_adjustment,
    main_model_parameters,
    train_overseers_independent,
)
from uhe.primitives.noise import AdaptiveNoiseSchedule
from uhe.viz import save_reconstruction_samples


# ── Adaptive config builder ────────────────────────────────────────────────
# Intention: build a real ExperimentConfig so build_adaptive_controller
# produces a live GroupGraphAdaptiveController. Graph parameters mirror the
# UHE decoder topology so the controller knows the node-bank it operates on.

def _make_adaptive_config(cfg: UHEConfig) -> _ALC_ExpCfg:  # folded here: 28 lines, kept exactly as they are
    return replace(_ALC_ExpCfg, **cfg)


# ── Edit-event optimizer helpers ───────────────────────────────────────────
# Ported directly from adaptive_layers/trainer.py.
# Intention: when the controller activates or retires a node slot, the
# optimizer's momentum buffers must be zeroed for that slot so stale
# gradient history from the old occupant doesn't contaminate the new one.

def _parse_graph_node_id(node_id: str) -> tuple[int, int]:  # folded here: 6 lines, kept exactly as they are
    return (int(node_id), int(node_id))


def _zero_optimizer_state_slice(
    optimizer: Optimizer, parameter: torch.nn.Parameter, item: object
) -> None:
    """Zero a slice of every momentum/variance tensor in the optimizer state."""
    state = optimizer.state.get(parameter)
    if not state:
        return
    for value in state.values():
        if torch.is_tensor(value) and value.shape == parameter.shape:
            value[item].zero_()


def _reset_node_optimizer_state(
    model: nn.Module, optimizer: Optimizer, node_id: str
) -> None:
    """Zero optimizer state for all weight slices owned by a single node slot."""
    parsed = _parse_graph_node_id(node_id)
    if parsed is None:
        return
    level, node_index = parsed
    backbone = getattr(model, "backbone", model)
    node_bank_size = int(getattr(backbone, "node_bank_size", 0))
    if node_bank_size <= 0:
        return

    named_parameters = dict(model.named_parameters())

    def _find(suffix: str) -> torch.nn.Parameter | None:
        for name, param in named_parameters.items():
            if name == suffix or name.endswith(f".{suffix}"):
                return param
        return None

    if level == 0:
        w = _find("level_zero.weight")
        b = _find("level_zero.bias")
        if w is not None and node_index < w.shape[0]:
            _zero_optimizer_state_slice(optimizer, w, node_index)
        if b is not None and node_index < b.shape[0]:
            _zero_optimizer_state_slice(optimizer, b, node_index)
    else:
        w = _find(f"level_weights.{level - 1}")
        b = _find(f"level_biases.{level - 1}")
        if w is not None and node_index < w.shape[0]:
            _zero_optimizer_state_slice(optimizer, w, node_index)
        if b is not None and node_index < b.shape[0]:
            _zero_optimizer_state_slice(optimizer, b, node_index)

    output_column = level * node_bank_size + node_index
    for name, param in named_parameters.items():
        is_output = name.endswith("classifier.weight") or (
            (".heads." in name or name.startswith("heads.")) and name.endswith(".weight")
        )
        if not is_output or param.ndim != 2 or output_column >= param.shape[1]:
            continue
        with torch.no_grad():
            param[:, output_column].zero_()
        _zero_optimizer_state_slice(optimizer, param, (slice(None), output_column))


def _zero_node_weights(model: nn.Module, node_id: str) -> None:
    """Zero weight rows for a node slot so retired/recycled slots start clean."""
    parsed = _parse_graph_node_id(node_id)
    if parsed is None:
        return
    level, node_index = parsed
    named_parameters = dict(model.named_parameters())

    def _find(suffix: str) -> torch.nn.Parameter | None:
        for name, param in named_parameters.items():
            if name == suffix or name.endswith(f".{suffix}"):
                return param
        return None

    with torch.no_grad():
        if level == 0:
            w = _find("level_zero.weight")
            b = _find("level_zero.bias")
            if w is not None and node_index < w.shape[0]:
                w[node_index].zero_()
            if b is not None and node_index < b.shape[0]:
                b[node_index].zero_()
        else:
            w = _find(f"level_weights.{level - 1}")
            b = _find(f"level_biases.{level - 1}")
            if w is not None and node_index < w.shape[0]:
                w[node_index].zero_()
            if b is not None and node_index < b.shape[0]:
                b[node_index].zero_()

    backbone = getattr(model, "backbone", model)
    node_bank_size = int(getattr(backbone, "node_bank_size", 0))
    if node_bank_size > 0:
        output_column = level * node_bank_size + node_index
        for name, param in named_parameters.items():
            is_output = name.endswith("classifier.weight") or (
                (".heads." in name or name.startswith("heads.")) and name.endswith(".weight")
            )
            if not is_output or param.ndim != 2 or output_column >= param.shape[1]:
                continue
            with torch.no_grad():
                param[:, output_column].zero_()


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
    """Clean optimizer state for every node activated or retired this step.

    Intention: new node activations must start with zero momentum so old
    gradient history from a previous occupant of that slot cannot interfere.
    Retired nodes are zeroed so they're clean for future reactivation.
    """
    for event in events:
        action = event.get("action", "")
        node_id = str(event.get("node_id", ""))
        if action in {"add_node", "push_node"} and node_id:
            _reset_node_optimizer_state(model, optimizer, node_id)
            _silence_node_output(model, node_id)
        retired_id = str(event.get("retired_node_id", ""))
        if retired_id:
            _zero_node_weights(model, retired_id)
            _reset_node_optimizer_state(model, optimizer, retired_id)


# ── External rebuild ───────────────────────────────────────────────────────
# Intention: when the node bank is full and a grow proposal is approved,
# the controller queues an external rebuild request. This function expands
# the backbone by calling rebuild_uhe_model with a larger node-bank config,
# transfers weights via load_growth_state, applies the pending edit, then
# rebuilds the optimizer with the new model's parameters while preserving
# the current learning rate. The alc_config.graph is mutated in-place so
# the controller sees the updated topology on subsequent calls.

def _apply_uhe_rebuild(
    uhe_config: UHEConfig,
    alc_config: _ALC_ExpCfg,
    model: UHEModel,
    optimizer: Optimizer,
    scheduler: LRScheduler | None,
    scaler: Any,
    controller: Any,
    request: dict[str, Any],
    device: torch.device,
    amp_enabled: bool,
) -> tuple[UHEModel, Optimizer, LRScheduler | None, Any, dict[str, Any]]:
    """Expand the PopUpGraph node bank and apply a pending structural edit.

    Returns:
        (new_model, new_optimizer, new_scheduler, new_scaler, event_dict)
        where event_dict is a log record describing what happened.
    """
    if not hasattr(model, "snapshot_growth_state") or not hasattr(model.backbone, "load_growth_state"):
        return model, optimizer, scheduler, scaler, {
            "type": "rebuild_skipped",
            "reason": "model_does_not_support_external_rebuild",
        }

    proposal = request["proposal"]
    rebuild_plan = dict(request.get("plan", {}))
    target_bank = max(
        int(rebuild_plan.get("target_node_bank_size", alc_config.graph.node_bank_size)),
        alc_config.graph.node_bank_size,
    )
    target_levels = max(
        int(rebuild_plan.get("target_max_levels", alc_config.graph.max_levels)),
        alc_config.graph.max_levels,
    )

    # Guard: don't grow past max_nodes.
    current_active = int(
        (model.backbone.active_mask > 0.5).sum().item()
        if hasattr(model.backbone, "active_mask") else 0
    )
    if proposal.action in {"add_node", "push_node"} and current_active >= alc_config.graph.max_nodes:
        return model, optimizer, scheduler, scaler, {
            "type": "rebuild_skipped",
            "action": proposal.action,
            "reason": "active_node_count_reached_max_nodes",
            "active_nodes": current_active,
        }

    # Snapshot current state.
    snapshot = model.snapshot_growth_state()
    head_state = model.backbone.classifier.state_dict()

    # Update alc_config.graph in-place so the controller knows the new topology.
    alc_config.graph = replace(
        alc_config.graph,
        node_bank_size=target_bank,
        max_levels=target_levels,
    )

    # Build a new UHEModel with expanded node bank.
    # Intention: uhe_config.decoder is a frozen-ish dataclass; create a
    # temporary overridden version via replace() rather than mutating in place.
    from dataclasses import replace as _replace
    new_decoder_cfg = _replace(
        uhe_config.decoder,
        node_bank_size=target_bank,
        max_levels=target_levels,
    )
    tmp_cfg = _replace(uhe_config, decoder=new_decoder_cfg)

    new_model = rebuild_uhe_model(tmp_cfg, snapshot, head_state).to(device)

    # Apply the pending edit to the rebuilt model.
    edit_result = new_model.backbone.apply_edit(proposal)
    if edit_result is None:
        # Roll back the config change.
        alc_config.graph = replace(
            alc_config.graph,
            node_bank_size=alc_config.graph.node_bank_size,
            max_levels=alc_config.graph.max_levels,
        )
        return model, optimizer, scheduler, scaler, {
            "type": "rebuild_failed",
            "action": proposal.action,
            "reason": "rebuilt_model_could_not_apply_edit",
        }

    # Rebuild optimizer for the new model, preserving the current LR.
    current_lr = optimizer.param_groups[0]["lr"]
    new_optimizer = _build_optimizer_with_lr(new_model, uhe_config, current_lr)
    new_scheduler: LRScheduler | None = None
    if scheduler is not None:
        new_scheduler = CosineAnnealingLR(
            new_optimizer,
            T_max=uhe_config.train.epochs,
            eta_min=uhe_config.train.min_learning_rate,
        )
    new_scaler = (
        torch.GradScaler(device=device.type, enabled=amp_enabled)
        if device.type == "cuda" else None
    )

    # Transfer controller's model reference to the new backbone.
    controller.model = new_model.backbone

    return new_model, new_optimizer, new_scheduler, new_scaler, {
        "type": "external_rebuild_applied",
        "action": proposal.action,
        "group_id": getattr(proposal, "group_id", None),
        "target_node_bank_size": target_bank,
        "target_max_levels": target_levels,
    }


@dataclass(frozen=True)
class TrainingResult:
    run_dir: Path
    summary: dict[str, Any]


def _build_optimizer(model: nn.Module, config: UHEConfig) -> Optimizer:
    return _build_optimizer_with_lr(model, config, config.train.learning_rate)


def _build_optimizer_with_lr(model: nn.Module, config: UHEConfig, lr: float) -> Optimizer:
    """Build optimizer with an explicit lr (used to preserve lr after rebuild)."""
    p = main_model_parameters(model)
    name = config.train.optimizer.lower()
    if name == "adamw":
        return AdamW(p, lr=lr, weight_decay=config.train.weight_decay)
    if name == "sgd":
        return SGD(p, lr=lr, weight_decay=config.train.weight_decay, momentum=0.9)
    raise ValueError(f"Unsupported optimizer '{config.train.optimizer}'.")


def _build_scheduler(optimizer: Optimizer, config: UHEConfig) -> LRScheduler | None:
    name = config.train.scheduler.lower()
    if name == "none":
        return None
    if name == "cosine":
        return CosineAnnealingLR(
            optimizer,
            T_max=config.train.epochs,
            eta_min=config.train.min_learning_rate,
        )
    raise ValueError(f"Unsupported scheduler '{config.train.scheduler}'.")


def _run_epoch(
    model: UHEModel,
    loader: torch.utils.data.DataLoader,
    loss_fn: UHELoss,
    optimizer: Optimizer | None,
    device: torch.device,
    amp_enabled: bool,
    scaler: torch.GradScaler | None,
    loss_config: Any,
    batch_callback: Callable[[dict[str, float]], None] | None = None,
    noise_schedule: AdaptiveNoiseSchedule | None = None,
    train_checkpoint_callback: Callable[[int, int], None] | None = None,
) -> tuple[LossComponents, UHEMetrics]:
    """Run one train or val epoch. Returns averaged loss components and metrics.

    Args:
        batch_callback: If provided, called after each training batch with
            running-average metrics {'loss', 'accuracy'}. Used to fire the
            adaptive controller's end_of_batch_events on every step.
            Only called when optimizer is not None (training mode).
        noise_schedule: If provided and in training mode, applies adaptive
            Gaussian noise to each batch before the encoder forward pass.
            Not applied during validation — val sees clean inputs so metrics
            reflect reconstruction quality without noise interference.
            Intention: denoising forces the encoder to learn robust structure
            rather than memorising exact scalar values at each position.
    """
    is_training = optimizer is not None
    model.train(is_training)

    mode_name = "Training" if is_training else "Validation"
    print(f"[epoch] Starting {mode_name} epoch with {len(loader)} batches...", flush=True)

    total_loss = LossComponents(total=0.0, content=0.0, modality=0.0, metadata=0.0)
    streaming_metrics = StreamingUHEMetrics()
    n_batches = 0

    # Running totals for the batch callback (updated incrementally so the
    # controller sees a smooth signal rather than a stale single-batch value).
    # Intention: running averages give more stable signals than per-batch spikes.
    _running_loss_sum = 0.0
    _running_acc_sum = 0.0

    autocast_ctx = (
        torch.autocast(device_type=device.type, dtype=torch.float16)
        if amp_enabled else nullcontext()
    )
    grad_ctx = nullcontext() if is_training else torch.inference_mode()

    for batch in loader:
        raw_binary, mod_tgt, meta_tgt, cont_tgt, c_mask = batch
        raw_binary = raw_binary.to(device, non_blocking=True)
        mod_tgt = mod_tgt.to(device, non_blocking=True)
        meta_tgt = meta_tgt.to(device, non_blocking=True)
        cont_tgt = cont_tgt.to(device, non_blocking=True)
        c_mask = c_mask.to(device, non_blocking=True)

        if is_training:
            optimizer.zero_grad(set_to_none=True)

        # Apply adaptive denoising noise to training batches.
        # Intention: the encoder receives a corrupted version of the input
        # and must reconstruct the original clean values. Noise amplitude
        # scales with per-sample differentiation (see primitives/noise.py),
        # so low-entropy data gets gentle corruption and high-variety data
        # gets up to ceiling corruption. Never applied during validation.
        if is_training and noise_schedule is not None:
            with torch.no_grad():
                raw_binary = noise_schedule(raw_binary)

        with grad_ctx, autocast_ctx:
            mod_logits, meta_pred, cont_pred = model(raw_binary)
            # Recurrent refinement: cont_pred is (B, passes, N). Loss gets all
            # passes (deep supervision); scoring uses the final pass.
            cont_final = cont_pred[:, -1] if cont_pred.dim() == 3 else cont_pred
            loss, components = loss_fn(
                mod_logits, meta_pred, cont_pred,
                mod_tgt, meta_tgt, cont_tgt, c_mask,
            )
            if is_training:
                apply_optimizer_adjustment(
                    optimizer,
                    live_overseer_adjustment(
                        model,
                        modality_logits=mod_logits,
                        metadata_pred=meta_pred,
                        content_pred=cont_final,
                        modality_target=mod_tgt,
                        metadata_target=meta_tgt,
                        content_target=cont_tgt,
                        content_mask=c_mask,
                    ),
                )

        if is_training:
            if scaler is not None:
                scaler.scale(loss).backward()
                scaler.step(optimizer)
                scaler.update()
            else:
                loss.backward()
                optimizer.step()
            train_overseers_independent(
                model,
                modality_logits=mod_logits.detach(),
                metadata_pred=meta_pred.detach(),
                content_pred=cont_final.detach(),
                modality_target=mod_tgt,
                metadata_target=meta_tgt,
                content_target=cont_tgt,
                content_mask=c_mask,
            )
            if train_checkpoint_callback is not None:
                train_checkpoint_callback(n_batches + 1, len(loader))

        # Quick per-batch content accuracy for the running signal.
        with torch.inference_mode():
            c_pred_clamp = cont_final.detach().float()
            c_tgt_clamp = cont_tgt.detach().float()
            mask_f = c_mask.float()
            within = ((c_pred_clamp - c_tgt_clamp).abs() <= loss_config.metadata_tolerance).float()
            n_real = mask_f.sum(dim=-1).clamp(min=1.0)
            batch_content_pct = float(((within * mask_f).sum(dim=-1) / n_real).mean().item())

        # Accumulate streaming metrics without retaining full-epoch tensors.
        total_loss = LossComponents(
            total=total_loss.total + components.total,
            content=total_loss.content + components.content,
            modality=total_loss.modality + components.modality,
            metadata=total_loss.metadata + components.metadata,
        )
        streaming_metrics.add(
            mod_logits.detach(),
            meta_pred.detach(),
            cont_final.detach(),
            mod_tgt,
            meta_tgt,
            cont_tgt,
            c_mask,
            loss_config,
        )
        n_batches += 1

        if n_batches % 20 == 0 or n_batches == len(loader):
            prefix = "[train]" if is_training else "[val]"
            print(
                f"  {prefix} batch {n_batches}/{len(loader)} - loss: {components.total:.4f} - content: {batch_content_pct*100:.1f}%",
                flush=True
            )

        # Fire batch-level adaptation.
        # Intention: the running average gives the controller a smooth signal
        # each batch rather than a one-batch spike. Only fired during training.
        if is_training and batch_callback is not None:
            _running_loss_sum += components.total
            _running_acc_sum += batch_content_pct
            running_metrics = {
                "loss": _running_loss_sum / n_batches,
                "accuracy": _running_acc_sum / n_batches,
            }
            batch_callback(running_metrics)

    n = max(n_batches, 1)
    avg_loss = LossComponents(
        total=total_loss.total / n,
        content=total_loss.content / n,
        modality=total_loss.modality / n,
        metadata=total_loss.metadata / n,
    )

    return avg_loss, streaming_metrics.compute()


def _log(run_dir: Path, record: dict) -> None:
    with open(run_dir / "events.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def _log_metric(run_dir: Path, record: dict) -> None:
    with open(run_dir / "metrics.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def train(config: UHEConfig) -> TrainingResult:
    """Run a full UHE training run.

    Args:
        config: Fully validated UHEConfig.

    Returns:
        TrainingResult with run_dir and summary dict.
    """
    torch.manual_seed(config.seed)

    device_str = config.device
    if device_str == "auto":
        device_str = "cuda" if torch.cuda.is_available() else "cpu"
    device = torch.device(device_str)
    pin_memory = device.type == "cuda"
    amp_enabled = config.train.amp and device.type == "cuda"

    # ── Run directory ──────────────────────────────────────────────────────
    from datetime import datetime
    ts = datetime.now().strftime("%Y%m%dT%H%M%S")
    run_dir = Path(config.output.root) / f"{ts}-{config.experiment_name}"
    run_dir.mkdir(parents=True, exist_ok=True)
    # Print immediately so the GUI can start watching the samples folder.
    # Intention: the GUI polls stdout for "run_dir=" to know where to watch.
    # Printing here (not at the end) gives live per-epoch image updates.
    print(f"[uhe] run_dir={run_dir}", flush=True)
    atomic_write_json(run_dir / "config.json", {
        "experiment_name": config.experiment_name,
        "seed": config.seed,
        "device": device_str,
        "encoder_dim": config.encoder.dim,
        "max_content_size": config.decoder.max_content_size,
        "epochs": config.train.epochs,
    }, indent=2)

    # ── Model + optimizer ─────────────────────────────────────────────────
    model = build_uhe_model(config).to(device)

    # Load warm start checkpoint if specified or if a prior run checkpoint exists.
    # Intention: ADAPTIVE — the standard trainer accumulates training across
    # sessions. Each new run continues from the last saved state in the output
    # root unless the checkpoint is incompatible (architecture changed), in
    # which case it starts fresh and logs a warning.
    checkpoint_loaded = False
    chk_path = config.train.warm_start_checkpoint
    if not chk_path:
        default_chk = Path(config.output.root) / "checkpoint_latest.pt"
        if default_chk.exists():
            chk_path = str(default_chk.resolve())

    start_epoch = 1
    _resumed_best_val = float("-inf")  # carried forward from checkpoint if one exists
    if chk_path and Path(chk_path).exists():
        print(f"[uhe] Resuming from checkpoint: {chk_path}", flush=True)
        try:
            # weights_only=False: checkpoint contains adaptive_layers custom classes
            # (GraphState etc.) which PyTorch 2.6+ blocks under weights_only=True.
            # These checkpoints are written by this trainer only -- trusted source.
            checkpoint = torch.load(chk_path, map_location=device, weights_only=False)
            model.load_growth_state(checkpoint["snapshot"])
            saved_epoch = checkpoint.get("epoch", 0)
            # Restore the best score so the improvement threshold is preserved across
            # sessions -- without this the first epoch always beats float("-inf") and
            # overwrites best_checkpoint.pt with a model that may be worse than the
            # prior best.
            _resumed_best_val = float(checkpoint.get("best_val_content_pct", float("-inf")))
            start_epoch = saved_epoch + 1
            config.train.epochs = saved_epoch + config.train.epochs
            print(
                f"[uhe] Continuing from epoch {start_epoch} "
                f"(prior best val content = {_resumed_best_val*100:.1f}%, "
                f"target total epochs = {config.train.epochs})",
                flush=True,
            )
            checkpoint_loaded = True
        except Exception as _chk_err:
            # Checkpoint incompatible (e.g. architecture change after config update).
            # Intention: ADAPTIVE -- stale checkpoints from a previous model shape
            # must not block training. Log the reason and start fresh rather than
            # crashing. The user can delete the checkpoint manually if they want to
            # suppress this message on future runs.
            print(
                f"[uhe] WARNING: checkpoint could not be loaded ({_chk_err}). "
                f"Starting fresh -- delete {chk_path} to suppress this message.",
                flush=True,
            )

    optimizer = _build_optimizer(model, config)
    scheduler = _build_scheduler(optimizer, config)
    scaler = (
        torch.GradScaler(device=device.type, enabled=amp_enabled)
        if device.type == "cuda" else None
    )
    loss_fn = UHELoss(config.loss)

    # Adaptive noise schedule for denoising training.
    # Intention: instantiated once and reused across all training epochs.
    # ceiling/floor come from TrainConfig so they can be tuned via TOML
    # without touching the module. Applied only during training batches —
    # val always sees clean inputs so metrics are comparable to inference.
    noise_schedule = AdaptiveNoiseSchedule(
        ceiling=config.train.noise_ceiling,
        floor=config.train.noise_floor,
    ).to(device)

    # Build real GroupGraphAdaptiveController.
    # Intention: _make_adaptive_config returns a mutable ExperimentConfig with
    # adaptive.enabled=True so build_adaptive_controller returns a live
    # GroupGraphAdaptiveController (not the disabled static fallback).
    # We keep _alc_cfg as a reference because _apply_uhe_rebuild mutates
    # _alc_cfg.graph in-place when the node bank grows -- the controller must
    # see the same object to know the updated topology.
    _alc_cfg = _make_adaptive_config(config)
    controller = build_adaptive_controller(_alc_cfg, model.backbone)

    _log(run_dir, {"type": "run_started", "experiment_name": config.experiment_name})
    for ev in controller.startup_events():
        _log(run_dir, ev)

    # ── Batch-level adaptation callback ───────────────────────────────────
    # Intention: _last_val_metrics is stale-but-stable -- the controller needs
    # SOME val signal each batch; we give it the most recent real one from the
    # previous epoch rather than nothing. Updated at the end of every epoch.
    _last_val_metrics: dict[str, float] = {"loss": 1.0, "accuracy": 0.0}
    # _adapt_state lets the batch callback (a closure) hand model/optimizer
    # updates back to the train() scope after an external rebuild.
    _adapt_state: dict[str, Any] = {
        "model": model, "optimizer": optimizer, "scaler": scaler,
    }
    epoch = 0  # declared here so closure can read it

    def _batch_adapt(running_train_metrics: dict[str, float]) -> None:
        """Fire the controller after each training batch; apply any rebuild."""
        nonlocal model, optimizer, scheduler, scaler
        batch_events = controller.end_of_batch_events(
            running_train_metrics, _last_val_metrics
        )
        _reset_optimizer_state_for_edit_events(model, optimizer, batch_events)
        for ev in batch_events:
            _log(run_dir, {"epoch": epoch, **ev})

        rebuild_req = (
            controller.consume_rebuild_request()
            if hasattr(controller, "consume_rebuild_request") else None
        )
        if rebuild_req is not None:
            model, optimizer, scheduler, scaler, rebuild_ev = _apply_uhe_rebuild(
                uhe_config=config,
                alc_config=_alc_cfg,
                model=model,
                optimizer=optimizer,
                scheduler=scheduler,
                scaler=scaler,
                controller=controller,
                request=rebuild_req,
                device=device,
                amp_enabled=amp_enabled,
            )
            _log(run_dir, {"epoch": epoch, **rebuild_ev})
            _adapt_state["model"] = model
            _adapt_state["optimizer"] = optimizer
            _adapt_state["scaler"] = scaler

    # Only wire the callback when the controller supports consume_rebuild_request.
    # Intention: StaticAdaptiveController never returns rebuild requests, so
    # there's nothing to consume -- skip the overhead on that path.
    batch_callback = (
        _batch_adapt if hasattr(controller, "consume_rebuild_request") else None
    )

    # Seed best score from prior checkpoint so the improvement bar carries forward.
    # Intention: ADAPTIVE -- the model only updates best_checkpoint.pt when it
    # genuinely beats what it has already achieved, not just the initialisation floor.
    best_val_content_pct = _resumed_best_val
    best_epoch = 0
    best_state: dict | None = None
    training_start = perf_counter()
    _early_stop_patience = max(15, config.train.epochs // 4)
    _early_stop_counter = 0
    _early_stopped = False

    for epoch in range(start_epoch, config.train.epochs + 1):
        epoch_start = perf_counter()

        # Sync model/optimizer in case a mid-epoch rebuild happened at the
        # end of the previous epoch's end_of_epoch_events call.
        model = _adapt_state["model"]
        optimizer = _adapt_state["optimizer"]
        scaler = _adapt_state["scaler"]

        # Rebuild dataset each epoch for fresh generated samples.
        train_loader, val_loader = build_dataloaders(
            data_config=config.data,
            decoder_config=config.decoder,
            seed=config.seed,
            pin_memory=pin_memory,
            epoch=epoch,
        )
        noise_schedule = AdaptiveNoiseSchedule(
            ceiling=config.train.noise_ceiling,
            floor=config.train.noise_floor,
        ).to(device)

        def _save_live_checkpoint(batch: int, total_batches: int) -> None:
            _payload = {
                "epoch": epoch - 1,
                "in_progress_epoch": epoch,
                "train_batch": batch,
                "train_total_batches": total_batches,
                "snapshot": model.snapshot_growth_state(),
                "config": config,
                "best_val_content_pct": best_val_content_pct,
            }
            atomic_torch_save(_payload, run_dir / "checkpoint_latest.pt")
            try:
                atomic_torch_save(_payload, Path(config.output.root) / "checkpoint_latest.pt")
            except Exception:
                pass

        train_loss, train_metrics = _run_epoch(
            model, train_loader, loss_fn, optimizer, device, amp_enabled, scaler,
            config.loss, batch_callback=batch_callback, noise_schedule=noise_schedule,
            train_checkpoint_callback=_save_live_checkpoint,
        )
        # Sync after train in case a mid-epoch rebuild changed model/optimizer.
        model = _adapt_state["model"]
        optimizer = _adapt_state["optimizer"]
        scaler = _adapt_state["scaler"]

        val_loss, val_metrics = _run_epoch(
            model, val_loader, loss_fn, None, device, False, None, config.loss,
        )

        if scheduler is not None:
            scheduler.step()

        apply_training_shape_adjustment(
            config,
            OverseerSignal(
                epoch=epoch,
                num_tori=0,
                holo_content_pct=val_metrics.content_pct,
                tori_content_pct=val_metrics.content_pct,
                holo_metadata_acc=val_metrics.metadata_accuracy,
                tori_metadata_acc=val_metrics.metadata_accuracy,
                holo_modality_acc=val_metrics.modality_accuracy,
                tori_modality_acc=val_metrics.modality_accuracy,
                epoch_seconds=perf_counter() - epoch_start,
            ),
            run_dir,
        )

        # Update stale val metrics for next epoch's batch callbacks.
        _last_val_metrics = {
            "loss": val_loss.total,
            "accuracy": val_metrics.content_pct,
        }

        # Epoch-level adaptation (EMA update + factor self-tuning).
        # Intention: epoch events consume accumulated statistics (resetting
        # EMA accumulators) and run growth-quality tracking. Also drives the
        # same structural edit proposals as batch events -- catching anything
        # the batch pass missed.
        epoch_events = controller.end_of_epoch_events(
            epoch,
            {"loss": train_loss.total, "accuracy": train_metrics.content_pct},
            {"loss": val_loss.total, "accuracy": val_metrics.content_pct},
        )
        _reset_optimizer_state_for_edit_events(model, optimizer, epoch_events)
        for ev in epoch_events:
            _log(run_dir, {"epoch": epoch, **ev})

        # Epoch-level rebuild (if end_of_epoch_events also queued one).
        epoch_rebuild_req = (
            controller.consume_rebuild_request()
            if hasattr(controller, "consume_rebuild_request") else None
        )
        if epoch_rebuild_req is not None:
            model, optimizer, scheduler, scaler, rebuild_ev = _apply_uhe_rebuild(
                uhe_config=config,
                alc_config=_alc_cfg,
                model=model,
                optimizer=optimizer,
                scheduler=scheduler,
                scaler=scaler,
                controller=controller,
                request=epoch_rebuild_req,
                device=device,
                amp_enabled=amp_enabled,
            )
            _log(run_dir, {"epoch": epoch, **rebuild_ev})
            _adapt_state["model"] = model
            _adapt_state["optimizer"] = optimizer
            _adapt_state["scaler"] = scaler

        epoch_seconds = perf_counter() - epoch_start
        print(
            f"[epoch {epoch:3d}/{config.train.epochs}]"
            f"  loss={train_loss.total:.4f}"
            f"  content={train_metrics.content_pct*100:.1f}%"
            f"  modality={train_metrics.modality_accuracy*100:.1f}%"
            f"  meta={train_metrics.metadata_accuracy*100:.1f}%"
            f"  val_content={val_metrics.content_pct*100:.1f}%"
            f"  ({epoch_seconds:.1f}s)",
            flush=True,
        )

        _log_metric(run_dir, {
            "epoch": epoch,
            "train_loss": train_loss.total,
            "train_content_loss": train_loss.content,
            "train_modality_loss": train_loss.modality,
            "train_metadata_loss": train_loss.metadata,
            "train_content_pct": train_metrics.content_pct,
            "train_modality_acc": train_metrics.modality_accuracy,
            "train_metadata_acc": train_metrics.metadata_accuracy,
            "val_loss": val_loss.total,
            "val_content_pct": val_metrics.content_pct,
            "val_modality_acc": val_metrics.modality_accuracy,
            "val_metadata_acc": val_metrics.metadata_accuracy,
            "epoch_seconds": epoch_seconds,
            "learning_rate": optimizer.param_groups[0]["lr"],
        })

        save_reconstruction_samples(
            model=model,
            run_dir=run_dir,
            epoch=epoch,
            max_content_size=config.decoder.max_content_size,
            device=device,
            metrics={
                "val_content_pct": val_metrics.content_pct,
                "val_modality_acc": val_metrics.modality_accuracy,
                "val_metadata_acc": val_metrics.metadata_accuracy,
                "train_loss": train_loss.total,
            },
            data_root=str(config.data.root),
            custom_image_dirs=config.data.custom_image_dirs,
        )

        # ── Checkpoint saving ──────────────────────────────────────────────
        # Take snapshot once per epoch (deepcopy is expensive; reuse for all
        # checkpoint paths to avoid calling snapshot_growth_state twice).
        epoch_snap = model.snapshot_growth_state()

        # Best-model checkpoint on val content_pct.
        # Intention: best_val_content_pct is seeded from the prior checkpoint so
        # this only fires when the model genuinely beats its all-time best, not
        # just the initialisation floor of float("-inf").
        if val_metrics.content_pct > best_val_content_pct:
            best_val_content_pct = val_metrics.content_pct
            best_epoch = epoch
            best_state = epoch_snap
            _best_payload = {
                "epoch": epoch,
                "snapshot": epoch_snap,
                "config": config,
                "best_val_content_pct": best_val_content_pct,
            }
            atomic_torch_save(_best_payload, run_dir / "best_checkpoint.pt")
            try:
                atomic_torch_save(_best_payload, Path(config.output.root) / "best_checkpoint.pt")
            except Exception:
                pass
            _early_stop_counter = 0
        else:
            _early_stop_counter += 1

        # Always overwrite checkpoint_latest.pt after every epoch so the next
        # session resumes exactly where this one stopped.
        _latest_payload = {
            "epoch": epoch,
            "snapshot": epoch_snap,
            "config": config,
            "best_val_content_pct": best_val_content_pct,
        }
        atomic_torch_save(_latest_payload, run_dir / "checkpoint_latest.pt")
        try:
            atomic_torch_save(_latest_payload, Path(config.output.root) / "checkpoint_latest.pt")
        except Exception:
            pass

        # Numbered milestone checkpoints at the configured interval.
        # Intention: milestone files let the user roll back to a specific epoch
        # without losing intermediate progress stored in checkpoint_latest.pt.
        if epoch % config.output.save_every == 0:
            atomic_torch_save(
                {"epoch": epoch, "snapshot": epoch_snap, "config": config,
                 "best_val_content_pct": best_val_content_pct},
                run_dir / f"checkpoint_epoch{epoch:04d}.pt",
            )

        if _early_stop_counter >= _early_stop_patience:
            _early_stopped = True
            _log(run_dir, {"type": "early_stopped", "epoch": epoch,
                           "reason": "val_content_pct_flatlined"})
            break

    total_seconds = perf_counter() - training_start
    summary = {
        "experiment_name": config.experiment_name,
        "best_epoch": best_epoch,
        "best_val_content_pct": best_val_content_pct,
        "epochs_run": epoch,
        "early_stopped": _early_stopped,
        "total_seconds": total_seconds,
        "encoder_dim": config.encoder.dim,
        "max_content_size": config.decoder.max_content_size,
    }
    atomic_write_json(run_dir / "summary.json", summary, indent=2)
    _log(run_dir, {"type": "run_completed", **summary})

    print(
        f"\n[done] best_val_content_pct={best_val_content_pct*100:.1f}%"
        f"  (epoch {best_epoch})  run_dir={run_dir}",
        flush=True,
    )
    return TrainingResult(run_dir=run_dir, summary=summary)
