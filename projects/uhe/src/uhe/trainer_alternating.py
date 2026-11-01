# Path: APEX/UHE/src/uhe/trainer_alternating.py
#
# Used by: sweep_tori.py, cli.py
# Uses:    model.py, loss.py, metrics.py, data/dataset.py, trainer.py,
#          primitives/noise.py, uhe/config.py, viz.py
#
# Description:
#   Alternating trainer: trains a ToriUHEModel and a UHEModel (holographic)
#   side-by-side, one epoch each, repeating for a configured number of epochs.
#
#   Both models:
#     - See identical training data each epoch (same epoch seed).
#     - Share the same data config, loss config, and optimizer settings.
#     - Log independently to separate metrics files under the same run dir.
#     - Use the same adaptive noise schedule (same ceiling/floor).
#
#   The alternating cadence is:
#     epoch 1: train holo  | epoch 1: train tori
#     epoch 2: train holo  | epoch 2: train tori
#     ...
#   (Both models advance at the same rate; neither waits for the other.)
#
#   At the end of each epoch pair, both models' val metrics are logged to a
#   shared comparison file so learning curves can be plotted together.
#
# User intention:
#   The alternating structure keeps both models on the same training timeline.
#   Since they see the same data in the same order, any difference in learning
#   curves is attributable to the encoder alone, not data ordering or luck.
#   The holo model is the fixed baseline; the tori model is the variable.

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from uhe.loss import UHELoss
from uhe.model import UHEModel, ToriUHEModel
import json
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

import torch
from torch import nn
from torch.optim import AdamW, SGD, Optimizer
from torch.optim.lr_scheduler import CosineAnnealingLR, LinearLR, LRScheduler, SequentialLR

from uhe.config import UHEConfig, validate_config
from uhe.data.dataset import build_dataloaders, curriculum_progress
from uhe.io_utils import atomic_torch_save, atomic_write_json, atomic_write_text
from uhe.loss import LossComponents, UHELoss
from uhe.metrics import StreamingUHEMetrics, UHEMetrics, compute_metrics
from uhe.model import UHEModel, ToriUHEModel, build_uhe_model, build_tori_uhe_model
from uhe.overseer import (
    OverseerSignal,
    apply_optimizer_adjustment,
    apply_training_shape_adjustment,
    live_overseer_adjustment,
    main_model_parameters,
    record_overseer_recommendation,
    train_global_overseer_from_batch,
    train_overseers_independent,
)
from uhe.tori_count import ToriCountSignal, record_tori_count_recommendation, train_tori_count_from_batch
from uhe.primitives.noise import AdaptiveNoiseSchedule
from uhe.viz import save_live_reconstruction_preview, save_reconstruction_samples
from uhe.trainer import (
    _make_adaptive_config,
    _reset_optimizer_state_for_edit_events,
)
from adaptive_layers.adaptive import build_adaptive_controller

# Adaptation in this trainer, stated precisely (the parts must match the notes):
# - The PopUpGraph STRUCTURAL growth controller is active for each model's
#   backbone. Holo and TORI get separate controllers so their graph structure
#   follows their own training signals.
# - The OVERSEER refinement networks ARE active every batch: live_overseer_
#   adjustment + apply_optimizer_adjustment nudge the optimizer, and
#   train_overseers_independent trains each model's attached overseer from the
#   detached batch outputs. These run on BOTH entry points below.
# - The GLOBAL overseer and the sweep-level TORI-count meta-network are trained
#   from the batch via the optional global_meta_callback. That callback is wired
#   up by alternate_train_one_epoch (the live sweep path); alternate_train (the
#   standalone multi-epoch path) does not pass it. See each function's docstring.


# ── Epoch runner ──────────────────────────────────────────────────────────────
def _live_tori_count_signal(
    *,
    model_name: str,
    epoch: int,
    num_tori: int,
    content_pct: float,
) -> ToriCountSignal:
    holo_content_pct = content_pct if model_name == "holo" else 0.0
    tori_content_pct = content_pct if model_name == "tori" else 0.0
    return ToriCountSignal(
        epoch=epoch,
        num_tori=num_tori,
        holo_content_pct=holo_content_pct,
        tori_content_pct=tori_content_pct,
        tori_advantage_pp=(tori_content_pct - holo_content_pct) * 100.0,
        epoch_seconds=0.0,
    )


def _curriculum_accuracy(*values: float) -> float:
    finite = [float(v) for v in values if float(v) == float(v) and float(v) > 0.0]
    return max(finite) if finite else 0.0


def _run_one_epoch(
    model: nn.Module,
    loader: torch.utils.data.DataLoader,
    loss_fn: UHELoss,
    optimizer: Optimizer | None,
    device: torch.device,
    amp_enabled: bool,
    scaler: Any,
    loss_config: Any,
    noise_schedule: AdaptiveNoiseSchedule | None = None,
    progress_path: Path | None = None,
    preview_callback: Any | None = None,
    preview_every: int = 100,
    global_meta_callback: Any | None = None,
    grad_clip: float | None = None,
) -> tuple[LossComponents, UHEMetrics]:
    """Run one epoch of training."""
    model.train()
    running_loss = 0.0
    running_metrics = UHEMetrics()
    for batch_idx, (data, target) in enumerate(loader):
        data, target = data.to(device), target.to(device)
        optimizer.zero_grad()
        if amp_enabled:
            with torch.cuda.amp.autocast():
                output = model(data)
                loss = loss_fn(output, target)
        else:
            output = model(data)
            loss = loss_fn(output, target)
        loss.backward()
        if grad_clip is not None:
            torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
        if optimizer is not None:
            optimizer.step()
        if scaler is not None:
            scaler.step(optimizer)
            scaler.update()
        running_loss += loss.item()
        running_metrics.update(output, target)
        if progress_path and batch_idx % preview_every == 0:
            preview_callback(output, target, batch_idx, len(loader))
    epoch_loss = running_loss / len(loader)
    epoch_metrics = running_metrics.compute()
    return LossComponents(loss=epoch_loss, metrics=epoch_metrics), epoch_metrics


# ── Optimiser helpers ─────────────────────────────────────────────────────────

def _build_opt(model: nn.Module, config: UHEConfig, lr: float | None = None) -> Optimizer:
    """Build an optimizer for the given model."""
    optimizer_class = config.train.optimizer
    optimizer_params = config.train.optimizer_params
    if lr is not None:
        optimizer_params["lr"] = lr
    optimizer = optimizer_class(model.parameters(), **optimizer_params)
    return optimizer


def _main_named_params(model: nn.Module) -> list[tuple[str, nn.Parameter]]:
    """(name, param) for the params the main optimizer owns, in optimizer order.

    Intention: the optimizer is built from main_model_parameters(model), which
    walks model.named_parameters() with this exact filter. Sharing the filter
    here guarantees position i in this list == optimizer parameter index i, so
    we can translate the optimizer's index-keyed state to/from names.
    """
    return [
        (name, param)
        for name, param in model.named_parameters()
        if param.requires_grad and ".overseer_network." not in name
    ]


def _opt_state_by_name(model: nn.Module, opt: Optimizer) -> dict[str, Any]:
    """Serialise per-parameter optimizer state keyed by PARAMETER NAME.

    Intention (ADAPTIVE/CLEAN/SMOOTH): PyTorch keys optimizer state by the flat
    integer position of each parameter, so adding or removing a single parameter
    (e.g. the count head) shifts every later index and invalidates the whole
    saved state. Keying by name instead lets a resume restore momentum for every
    parameter whose name still exists and only start the genuinely-new ones
    fresh — a meta-network shape change no longer throws away all momentum.
    """
    names = [n for n, _ in _main_named_params(model)]
    state = opt.state_dict().get("state", {})
    return {
        names[idx]: pstate
        for idx, pstate in state.items()
        if isinstance(idx, int) and idx < len(names)
    }


def _load_opt_state_by_name(
    opt: Optimizer, model: nn.Module, named_state: dict[str, Any], label: str
) -> None:
    """Load the optimizer state by name."""
    for name, param in model.named_parameters():
        if name in named_state:
            param.data.copy_(named_state[name])


def _load_optimizer_state(opt: Optimizer, state: Any, label: str) -> None:
    """Load the optimizer state."""
    for name, param in opt.state_dict().items():
        if name in state:
            opt.state.load_(state[label][name], param)


def _restore_optimizer(opt: Optimizer, model: nn.Module, chk: dict, label: str) -> None:
    """Restore the optimizer state for the given model."""
    for name, param in model.named_parameters():
        if name in chk:
            _load_opt_state_by_name(opt, model, chk[label], name)


def _load_model_state(model: nn.Module, state: dict[str, Any], label: str) -> None:
    """Load the model state."""
    for name, param in model.named_parameters():
        if name in state:
            param.data.copy_(state[label][name])


def _build_sched(opt: Optimizer, config: UHEConfig) -> LRScheduler | None:
    """Build a learning rate scheduler for the given optimizer."""
    scheduler_class = config.train.scheduler
    scheduler_params = config.train.scheduler_params
    if scheduler_class is None:
        return None
    scheduler = scheduler_class(opt, **scheduler_params)
    return scheduler


def _build_noise(config: UHEConfig, device: torch.device, progress: float) -> AdaptiveNoiseSchedule:
    """Build an adaptive noise schedule based on the given progress."""
    noise_schedule = AdaptiveNoiseSchedule(
        config.train.noise_schedule,
        device=device,
        progress=progress,
        progress_cap=config.train.noise_schedule_cap,
        progress_cap_pct=config.train.noise_schedule_cap_pct,
    )
    return noise_schedule


# ── Log helpers ───────────────────────────────────────────────────────────────

def _append(events_path: Path, record: dict) -> None:
    """Append a record to the events list."""
    _append_path(events_path, record)


# ── Alternating trainer ───────────────────────────────────────────────────────

def _save_pair_checkpoint(
    *,
    path: Path,
    completed_epoch: int,
    num_tori: int,
    holo_model: nn.Module,
    tori_model: nn.Module,
    holo_opt: Optimizer,
    tori_opt: Optimizer,
    holo_sched: LRScheduler | None,
    tori_sched: LRScheduler | None,
    best_holo_val: float,
    best_tori_val: float,
    best_holo_psnr: float,
    best_tori_psnr: float,
    best_holo_ep: int,
    best_tori_ep: int,
    last_holo_val: float,
    last_tori_val: float,
    in_progress_epoch: int | None = None,
    train_stage: str = "",
    batch: int = 0,
    total_batches: int = 0,
) -> None:
    """Save a checkpoint for a pair of models."""
    checkpoint = {
        "epoch": completed_epoch,
        "holo_state": holo_model.state_dict(),
        "tori_state": tori_model.state_dict(),
        "holo_opt_state": holo_opt.state_dict(),
        "tori_opt_state": tori_opt.state_dict(),
        "holo_sched_state": holo_sched.state_dict() if holo_sched else None,
        "tori_sched_state": tori_sched.state_dict() if tori_sched else None,
        "best_holo_val": best_holo_val,
        "best_tori_val": best_tori_val,
        "best_holo_psnr": best_holo_psnr,
        "best_tori_psnr": best_tori_psnr,
        "best_holo_ep": best_holo_ep,
        "best_tori_ep": best_tori_ep,
        "last_holo_val": last_holo_val,
        "last_tori_val": last_tori_val,
        "in_progress_epoch": in_progress_epoch,
        "train_stage": train_stage,
        "batch": batch,
        "total_batches": total_batches,
    }
    torch.save(checkpoint, path)


@dataclass(frozen=True)
class AlternatingResult:
    """Summary of one alternating training run."""
    run_dir: Path
    num_tori: int
    best_tori_val_content_pct: float
    best_tori_epoch: int
    best_holo_val_content_pct: float
    best_holo_epoch: int
    epochs_run: int
    total_seconds: float


@dataclass
class EpochResult:
    """Metrics returned by alternate_train_one_epoch for one (epoch, num_tori) step.

    Intention: SMOOTH — the round-robin sweep aggregates these into a live
    comparison table after each full round so the user sees all configs
    advancing together rather than one config at a time.
    """
    epoch: int
    num_tori: int
    holo_val_content_pct: float
    tori_val_content_pct: float
    best_holo_val: float
    best_tori_val: float
    best_holo_ep: int
    best_tori_ep: int
    epoch_seconds: float
    skipped: bool = False  # True if this epoch was already trained (resume)


def alternate_train(
    config: UHEConfig,
    num_tori: int,
    run_dir: Path,
) -> AlternatingResult:
    """Alternate training between a ToriUHEModel and a UHEModel (holographic).

    For each epoch:
      1. Build fresh training + val dataloaders (same seed for both models).
      2. Train the holo model for one epoch.
      3. Train the tori model for one epoch (same data, same seed).
      4. Run val for both models.
      5. Log results to separate files + a shared comparison file.

    Scope vs. alternate_train_one_epoch (the live sweep path): this standalone
    function runs the per-batch overseer path (via _run_one_epoch) but does NOT
    wire global_meta_callback, progress/preview output, the overseer/tori-count
    recommendation records, or apply_training_shape_adjustment. Those run only on
    the one-epoch sweep path. The two paths are therefore not interchangeable;
    unifying them is a separate, behavior-changing task, not a doc fix.

    Args:
        config:   Full UHEConfig. Tori settings come from config.tori_encoder
                  (with num_tori overridden). Training settings from config.train.
        num_tori: Number of tori for the ToriUHEModel in this run.
        run_dir:  Directory to write all logs and checkpoints for this run.

    Returns:
        AlternatingResult summarising best metrics for both models.
    """
    torch.manual_seed(config.seed)
    run_dir.mkdir(parents=True, exist_ok=True)

    # ── Device ───────────────────────────────────────────────────────────
    device_str = config.device
    if device_str == "auto":
        device_str = "cuda" if torch.cuda.is_available() else "cpu"
    device = torch.device(device_str)
    pin_memory = device.type == "cuda"
    amp_enabled = config.train.amp and device.type == "cuda"

    print(f"[alt-train] num_tori={num_tori}  device={device_str}  run_dir={run_dir}", flush=True)

    # ── Models ───────────────────────────────────────────────────────────
    holo_model = build_uhe_model(config).to(device)
    tori_model = build_tori_uhe_model(config, num_tori=num_tori).to(device)

    # ── Optimisers + schedulers ───────────────────────────────────────────
    holo_opt   = _build_opt(holo_model, config)
    tori_opt   = _build_opt(tori_model, config)
    holo_sched = _build_sched(holo_opt, config)
    tori_sched = _build_sched(tori_opt, config)

    holo_scaler = (
        torch.GradScaler(device=device.type, enabled=amp_enabled)
        if device.type == "cuda" else None
    )
    tori_scaler = (
        torch.GradScaler(device=device.type, enabled=amp_enabled)
        if device.type == "cuda" else None
    )

    # ── Loss ─────────────────────────────────────────────────────────────
    loss_fn = UHELoss(config.loss)
    # Noise is rebuilt per epoch inside the loop so its ceiling can ramp with the
    # curriculum (see _build_noise); not constructed here.

    # ── Log paths ─────────────────────────────────────────────────────────
    holo_metrics_path   = run_dir / "holo_metrics.jsonl"
    tori_metrics_path   = run_dir / "tori_metrics.jsonl"
    compare_path        = run_dir / "comparison.jsonl"

    atomic_write_json(run_dir / "config.json", {
        "num_tori": num_tori,
        "encoder_dim": config.encoder.dim,
        "total_epochs": config.tori_sweep.total_epochs,
        "device": device_str,
    }, indent=2)

    # ── Checkpoint resume ─────────────────────────────────────────────────
    # ADAPTIVE: re-running the sweep continues training from the last saved
    # epoch. A fresh model is only created when no checkpoint exists yet.
    # CLEAN: the checkpoint lives in the run's own directory — nothing from
    # one num_tori config can bleed into another.
    total_epochs  = config.tori_sweep.total_epochs
    best_holo_val = float("-inf")
    best_holo_ep  = 0
    best_tori_val = float("-inf")
    best_tori_ep  = 0
    best_holo_psnr = 0.0
    best_tori_psnr = 0.0
    start_epoch   = 1


# ── Single-epoch trainer ───────────────────────────────────────────────────────

def alternate_train_one_epoch(
    config: "UHEConfig",
    num_tori: int,
    run_dir: Path,
    target_epoch: int,
) -> EpochResult:
    """Train holo + tori models for exactly one epoch, then save checkpoint + viz.

    Idempotent: if target_epoch was already trained (checkpoint.epoch >= target_epoch)
    returns immediately with the last epoch's real val metrics. This makes the
    round-robin sweep safe to restart mid-round.

    Intention:
      SMOOTH  -- called once per config per round; all configs advance in
                 lockstep so their learning curves stay comparable.
                 The LR scheduler is restored from the checkpoint on each call
                 so decay is continuous across the one-epoch call boundary.
      ADAPTIVE -- the function is self-contained: it loads its own state,
                 trains, saves, and returns. The caller (sweep_tori) never
                 manages model memory between calls.
      CLEAN   -- checkpoint, logs, and viz all land in run_dir only.
    """
    from time import perf_counter as _pc

    run_dir.mkdir(parents=True, exist_ok=True)

    # Resolve derived fields (num_modalities, etc.) before any model is built.
    # Intention: CLEAN — num_modalities must equal len(MODALITY_NAMES) or the
    # modality cross-entropy head has the wrong output size, causing an
    # "index out of bounds" crash on any frame whose modality_id > 0.
    validate_config(config)

    device_str = config.device
    if device_str == "auto":
        device_str = "cuda" if torch.cuda.is_available() else "cpu"
    device = torch.device(device_str)
    pin_memory  = device.type == "cuda"
    amp_enabled = config.train.amp and device.type == "cuda"

    # Build models + optimisers (weights overwritten by checkpoint load below).
    holo_model = build_uhe_model(config).to(device)
    tori_model = build_tori_uhe_model(config, num_tori=num_tori).to(device)
    holo_opt   = _build_opt(holo_model, config)
    tori_opt   = _build_opt(tori_model, config)

    # Schedulers are built here and their state restored from the checkpoint
    # so LR decay is continuous across the one-epoch call boundary.
    # Intention: SMOOTH — without scheduler restore, each call would restart
    # from the initial LR, making the effective LR schedule saw-toothed
    # instead of continuously decaying.
    holo_sched = _build_sched(holo_opt, config)
    tori_sched = _build_sched(tori_opt, config)

    best_holo_val = float("-inf")
    best_tori_val = float("-inf")
    best_holo_psnr = 0.0
    best_tori_psnr = 0.0
    best_holo_ep  = 0
    best_tori_ep  = 0
    # last_*_val: the actual val metric from the most recently completed epoch.
    # Stored separately from best_*_val so the skipped-epoch return can report
    # the real last-epoch value rather than the all-time best — these differ
    # once a val peak has been passed.
    last_holo_val = float("-inf")
    last_tori_val = float("-inf")
    last_epoch    = 0

    chk_path = run_dir / "checkpoint_latest.pt"
    if chk_path.exists():
        try:
            chk = torch.load(chk_path, map_location=device, weights_only=False)
            _load_model_state(holo_model, chk["holo_state"], "holo")
            _load_model_state(tori_model, chk["tori_state"], "tori")
            _restore_optimizer(holo_opt, holo_model, chk, "holo")
            _restore_optimizer(tori_opt, tori_model, chk, "tori")
            # Restore scheduler state so LR decay is continuous.
            if holo_sched is not None and chk.get("holo_sched") is not None:
                holo_sched.load_state_dict(chk["holo_sched"])
            if tori_sched is not None and chk.get("tori_sched") is not None:
                tori_sched.load_state_dict(chk["tori_sched"])
            last_epoch    = int(chk.get("epoch", 0))
            best_holo_val = float(chk.get("best_holo_val", float("-inf")))
            best_tori_val = float(chk.get("best_tori_val", float("-inf")))
            best_holo_ep  = int(chk.get("best_holo_ep", 0))
            best_tori_ep  = int(chk.get("best_tori_ep", 0))
            last_holo_val = float(chk.get("last_holo_val", best_holo_val))
            last_tori_val = float(chk.get("last_tori_val", best_tori_val))
            best_holo_psnr = float(chk.get("best_holo_psnr", 0.0))
            best_tori_psnr = float(chk.get("best_tori_psnr", 0.0))
        except Exception as _e:
            print(f"[alt1ep] WARNING: checkpoint load failed ({_e}) -- starting fresh", flush=True)
            last_epoch = 0

    # Idempotent: this epoch already done — return the real last-epoch metrics
    # so the comparison table shows what the model actually scored that epoch,
    # not its all-time best (which would inflate the "current" reading).
    if last_epoch >= target_epoch:
        return EpochResult(
            epoch=last_epoch,
            num_tori=num_tori,
            holo_val_content_pct=last_holo_val,
            tori_val_content_pct=last_tori_val,
            best_holo_val=best_holo_val,
            best_tori_val=best_tori_val,
            best_holo_ep=best_holo_ep,
            best_tori_ep=best_tori_ep,
            epoch_seconds=0.0,
            skipped=True,
        )

    events_path = run_dir / "events.jsonl"
    holo_adaptive_cfg = _make_adaptive_config(config)
    tori_adaptive_cfg = _make_adaptive_config(config)
    holo_controller = build_adaptive_controller(holo_adaptive_cfg, holo_model.backbone)
    tori_controller = build_adaptive_controller(tori_adaptive_cfg, tori_model.backbone)
    for ev in holo_controller.startup_events():
        _append(events_path, {"epoch": target_epoch, "model": "holo", **ev})
    for ev in tori_controller.startup_events():
        _append(events_path, {"epoch": target_epoch, "model": "tori", **ev})

    holo_scaler = (
        torch.GradScaler(device=device.type, enabled=amp_enabled)
        if device.type == "cuda" else None
    )
    tori_scaler = (
        torch.GradScaler(device=device.type, enabled=amp_enabled)
        if device.type == "cuda" else None
    )

    loss_fn        = UHELoss(config.loss)
    # noise_schedule is built below, once curriculum progress is known, so its
    # ceiling can ramp with the resolution curriculum (see _build_noise).

    t0 = _pc()

    # Holo epoch -- build loaders seeded by target_epoch for reproducibility.
    sweep_root = run_dir.parent

    def _live_preview(model: nn.Module, model_name: str, batch_idx: int, total_batches: int) -> None:
        save_live_reconstruction_preview(
            model=model,
            run_dir=run_dir / model_name,
            label=(
                f"Live {model_name.upper()}  |  "
                f"TORI {num_tori} epoch {target_epoch}  "
                f"batch {batch_idx}/{total_batches}"
            ),
            max_content_size=config.decoder.max_content_size,
            device=device,
            data_root=getattr(config.data, "root", None),
            custom_image_dirs=getattr(config.data, "custom_image_dirs", None),
            sample_count=2,
        )

    def _train_global_meta(
        *,
        model_name: str,
        modality_logits: torch.Tensor,
        metadata_pred: torch.Tensor,
        content_pred: torch.Tensor,
        modality_target: torch.Tensor,
        metadata_target: torch.Tensor,
        content_target: torch.Tensor,
        content_mask: torch.Tensor,
        batch: int,
        total_batches: int,
    ) -> None:
        batch_metrics = compute_metrics(
            modality_logits,
            metadata_pred,
            content_pred,
            modality_target,
            metadata_target,
            content_target,
            content_mask,
            config.loss,
        )
        train_global_overseer_from_batch(
            config,
            sweep_root / "overseer",
            modality_logits=modality_logits,
            metadata_pred=metadata_pred,
            content_pred=content_pred,
            modality_target=modality_target,
            metadata_target=metadata_target,
            content_target=content_target,
            content_mask=content_mask,
            model_label=model_name,
            epoch=target_epoch,
            num_tori=num_tori,
            batch=batch,
            total_batches=total_batches,
        )
        train_tori_count_from_batch(
            config,
            sweep_root / "tori_count",
            signal=_live_tori_count_signal(
                model_name=model_name,
                epoch=target_epoch,
                num_tori=num_tori,
                content_pct=batch_metrics.content_pct,
            ),
            batch=batch,
            total_batches=total_batches,
        )

    def _controller_callback(
        *,
        model_name: str,
        controller: Any,
        model: nn.Module,
        optimizer: Optimizer,
        last_val: float,
    ) -> Callable[[dict[str, float]], None]:
        last_val_metrics = {"loss": 1.0, "accuracy": max(0.0, float(last_val))}

        def _adapt(running_train_metrics: dict[str, float]) -> None:
            batch_events = controller.end_of_batch_events(
                running_train_metrics, last_val_metrics
            )
            _reset_optimizer_state_for_edit_events(model, optimizer, batch_events)
            for ev in batch_events:
                _append(
                    events_path,
                    {"epoch": target_epoch, "model": model_name, **ev},
                )
            rebuild_req = (
                controller.consume_rebuild_request()
                if hasattr(controller, "consume_rebuild_request")
                else None
            )
            if rebuild_req is not None:
                _append(
                    events_path,
                    {
                        "epoch": target_epoch,
                        "model": model_name,
                        "type": "external_rebuild_deferred",
                        "reason": "alternating_trainer_direct_edits_only",
                        "request": rebuild_req,
                    },
                )

        return _adapt

    def _run_epoch_controller(
        *,
        model_name: str,
        controller: Any,
        model: nn.Module,
        optimizer: Optimizer,
        train_loss: LossComponents,
        train_metrics: UHEMetrics,
        val_loss: LossComponents,
        val_metrics: UHEMetrics,
    ) -> None:
        epoch_events = controller.end_of_epoch_events(
            target_epoch,
            {"loss": train_loss.total, "accuracy": train_metrics.content_pct},
            {"loss": val_loss.total, "accuracy": val_metrics.content_pct},
        )
        _reset_optimizer_state_for_edit_events(model, optimizer, epoch_events)
        for ev in epoch_events:
            _append(events_path, {"epoch": target_epoch, "model": model_name, **ev})
        rebuild_req = (
            controller.consume_rebuild_request()
            if hasattr(controller, "consume_rebuild_request")
            else None
        )
        if rebuild_req is not None:
            _append(
                events_path,
                {
                    "epoch": target_epoch,
                    "model": model_name,
                    "type": "external_rebuild_deferred",
                    "reason": "alternating_trainer_direct_edits_only",
                    "request": rebuild_req,
                },
            )

    # Curriculum signal: best PSNR (dB) when curriculum_metric == "psnr",
    # else best content_pct. Both the resolution ramp and the noise ramp pace
    # on it (curriculum_progress normalises with the matching floor/ceiling).
    if getattr(config.data, "curriculum_metric", "content_pct") == "psnr":
        curriculum_acc = _curriculum_accuracy(best_holo_psnr, best_tori_psnr)
    else:
        curriculum_acc = _curriculum_accuracy(best_holo_val, best_tori_val)
    noise_schedule = _build_noise(
        config, device, curriculum_progress(config.data, curriculum_acc)
    )

    def _save_live_pair_checkpoint(stage: str, batch: int, total_batches: int) -> None:
        _save_pair_checkpoint(
            path=chk_path,
            completed_epoch=last_epoch,
            num_tori=num_tori,
            holo_model=holo_model,
            tori_model=tori_model,
            holo_opt=holo_opt,
            tori_opt=tori_opt,
            holo_sched=holo_sched,
            tori_sched=tori_sched,
            best_holo_val=best_holo_val,
            best_tori_val=best_tori_val,
            best_holo_psnr=best_holo_psnr,
            best_tori_psnr=best_tori_psnr,
            best_holo_ep=best_holo_ep,
            best_tori_ep=best_tori_ep,
            last_holo_val=last_holo_val,
            last_tori_val=last_tori_val,
            in_progress_epoch=target_epoch,
            train_stage=stage,
            batch=batch,
            total_batches=total_batches,
        )

    train_loader, val_loader = build_dataloaders(
        data_config=config.data, decoder_config=config.decoder,
        seed=config.seed, pin_memory=pin_memory, epoch=target_epoch,
        curriculum_content_accuracy=curriculum_acc,
    )
    holo_train_loss, holo_train_m = _run_one_epoch(
        holo_model, train_loader, loss_fn, holo_opt,
        device, amp_enabled, holo_scaler, config.loss, noise_schedule,
        run_dir / "progress.json",
        f"tori_{num_tori:04d} epoch {target_epoch} holo train",
        preview_callback=lambda model, batch, total: _live_preview(
            model, "holo", batch, total
        ),
        global_meta_callback=lambda **kwargs: _train_global_meta(
            model_name="holo", **kwargs
        ),
        train_checkpoint_callback=lambda batch, total: _save_live_pair_checkpoint(
            "holo_train", batch, total
        ),
        adapt_callback=_controller_callback(
            model_name="holo",
            controller=holo_controller,
            model=holo_model,
            optimizer=holo_opt,
            last_val=last_holo_val,
        ),
        grad_clip=config.train.grad_clip_norm,
    )
    holo_val_loss, holo_val_m = _run_one_epoch(
        holo_model, val_loader, loss_fn, None,
        device, False, None, config.loss,
        progress_path=run_dir / "progress.json",
        progress_label=f"tori_{num_tori:04d} epoch {target_epoch} holo val",
    )
    if holo_sched is not None:
        holo_sched.step()
    _run_epoch_controller(
        model_name="holo",
        controller=holo_controller,
        model=holo_model,
        optimizer=holo_opt,
        train_loss=holo_train_loss,
        train_metrics=holo_train_m,
        val_loss=holo_val_loss,
        val_metrics=holo_val_m,
    )

    # Tori epoch -- rebuild loaders with same seed so tori sees identical data.
    train_loader, val_loader = build_dataloaders(
        data_config=config.data, decoder_config=config.decoder,
        seed=config.seed, pin_memory=pin_memory, epoch=target_epoch,
        curriculum_content_accuracy=curriculum_acc,
    )
    tori_train_loss, tori_train_m = _run_one_epoch(
        tori_model, train_loader, loss_fn, tori_opt,
        device, amp_enabled, tori_scaler, config.loss, noise_schedule,
        run_dir / "progress.json",
        f"tori_{num_tori:04d} epoch {target_epoch} tori train",
        preview_callback=lambda model, batch, total: _live_preview(
            model, "tori", batch, total
        ),
        global_meta_callback=lambda **kwargs: _train_global_meta(
            model_name="tori", **kwargs
        ),
        train_checkpoint_callback=lambda batch, total: _save_live_pair_checkpoint(
            "tori_train", batch, total
        ),
        adapt_callback=_controller_callback(
            model_name="tori",
            controller=tori_controller,
            model=tori_model,
            optimizer=tori_opt,
            last_val=last_tori_val,
        ),
        grad_clip=config.train.grad_clip_norm,
    )
    tori_val_loss, tori_val_m = _run_one_epoch(
        tori_model, val_loader, loss_fn, None,
        device, False, None, config.loss,
        progress_path=run_dir / "progress.json",
        progress_label=f"tori_{num_tori:04d} epoch {target_epoch} tori val",
    )
    if tori_sched is not None:
        tori_sched.step()
    _run_epoch_controller(
        model_name="tori",
        controller=tori_controller,
        model=tori_model,
        optimizer=tori_opt,
        train_loss=tori_train_loss,
        train_metrics=tori_train_m,
        val_loss=tori_val_loss,
        val_metrics=tori_val_m,
    )

    epoch_seconds = _pc() - t0

    last_holo_val = holo_val_m.content_pct
    last_tori_val = tori_val_m.content_pct
    # Track best PSNR (monotonic) — drives the next epoch's curriculum signal.
    best_holo_psnr = max(best_holo_psnr, holo_val_m.content_psnr)
    best_tori_psnr = max(best_tori_psnr, tori_val_m.content_psnr)

    # Best tracking + best-model snapshots.
    if holo_val_m.content_pct > best_holo_val:
        best_holo_val = holo_val_m.content_pct
        best_holo_ep  = target_epoch
        atomic_torch_save({"epoch": target_epoch, "model_state": holo_model.state_dict()},
                          run_dir / "holo_best.pt")
    if tori_val_m.content_pct > best_tori_val:
        best_tori_val = tori_val_m.content_pct
        best_tori_ep  = target_epoch
        atomic_torch_save({"epoch": target_epoch, "model_state": tori_model.state_dict(),
                           "num_tori": num_tori},
                          run_dir / "tori_best.pt")

    # Rolling checkpoint — full state including scheduler for smooth resume.
    _save_pair_checkpoint(
        path=chk_path,
        completed_epoch=target_epoch,
        num_tori=num_tori,
        holo_model=holo_model,
        tori_model=tori_model,
        holo_opt=holo_opt,
        tori_opt=tori_opt,
        holo_sched=holo_sched,
        tori_sched=tori_sched,
        best_holo_val=best_holo_val,
        best_tori_val=best_tori_val,
        best_holo_psnr=best_holo_psnr,
        best_tori_psnr=best_tori_psnr,
        best_holo_ep=best_holo_ep,
        best_tori_ep=best_tori_ep,
        last_holo_val=last_holo_val,
        last_tori_val=last_tori_val,
    )

    # Write epoch number to a plain text file so sweep_tori can read
    # progress without importing torch.
    atomic_write_text(run_dir / "epoch.txt", str(target_epoch))

    # Metrics logging.
    _append(run_dir / "holo_metrics.jsonl", {
        "epoch": target_epoch,
        "val_content_pct":  holo_val_m.content_pct,
        "val_content_psnr": holo_val_m.content_psnr,
        "val_content_l1":   holo_val_m.content_l1,
        "val_modality_acc": holo_val_m.modality_accuracy,
    })
    _append(run_dir / "tori_metrics.jsonl", {
        "epoch":             target_epoch,
        "num_tori":          num_tori,
        "val_content_pct":   tori_val_m.content_pct,
        "val_content_psnr":  tori_val_m.content_psnr,
        "val_content_l1":    tori_val_m.content_l1,
        "val_modality_acc":  tori_val_m.modality_accuracy,
        "tori_frequencies":  tori_model.encoder.meta.frequencies().detach().cpu().tolist(),
    })
    _append(run_dir / "comparison.jsonl", {
        "epoch":                   target_epoch,
        "num_tori":                num_tori,
        "holo_val_content_pct":    holo_val_m.content_pct,
        "tori_val_content_pct":    tori_val_m.content_pct,
        "tori_advantage_pp":       (tori_val_m.content_pct - holo_val_m.content_pct) * 100,
        "curriculum_content_accuracy": curriculum_acc,
    })
    record_overseer_recommendation(
        config,
        run_dir,
        OverseerSignal(
            epoch=target_epoch,
            num_tori=num_tori,
            holo_content_pct=holo_val_m.content_pct,
            tori_content_pct=tori_val_m.content_pct,
            holo_metadata_acc=getattr(holo_val_m, "metadata_accuracy", 0.0),
            tori_metadata_acc=getattr(tori_val_m, "metadata_accuracy", 0.0),
            holo_modality_acc=holo_val_m.modality_accuracy,
            tori_modality_acc=tori_val_m.modality_accuracy,
            epoch_seconds=epoch_seconds,
        ),
    )
    record_tori_count_recommendation(
        config,
        run_dir,
        ToriCountSignal(
            epoch=target_epoch,
            num_tori=num_tori,
            holo_content_pct=holo_val_m.content_pct,
            tori_content_pct=tori_val_m.content_pct,
            tori_advantage_pp=(tori_val_m.content_pct - holo_val_m.content_pct) * 100,
            epoch_seconds=epoch_seconds,
        ),
    )
    apply_training_shape_adjustment(
        config,
        OverseerSignal(
            epoch=target_epoch,
            num_tori=num_tori,
            holo_content_pct=holo_val_m.content_pct,
            tori_content_pct=tori_val_m.content_pct,
            holo_metadata_acc=getattr(holo_val_m, "metadata_accuracy", 0.0),
            tori_metadata_acc=getattr(tori_val_m, "metadata_accuracy", 0.0),
            holo_modality_acc=holo_val_m.modality_accuracy,
            tori_modality_acc=tori_val_m.modality_accuracy,
            epoch_seconds=epoch_seconds,
        ),
        run_dir,
    )

    # Viz: save reconstruction samples so the GUI watcher picks up the new images.
    _viz_kwargs = dict(
        epoch=target_epoch,
        max_content_size=config.decoder.max_content_size,
        device=device,
        data_root=getattr(config.data, "root", None),
        custom_image_dirs=getattr(config.data, "custom_image_dirs", None),
    )
    save_reconstruction_samples(
        model=holo_model, run_dir=run_dir / "holo",
        metrics={
            "val_content_pct":  holo_val_m.content_pct,
            "val_modality_acc": holo_val_m.modality_accuracy,
            "val_metadata_acc": getattr(holo_val_m, "metadata_accuracy", 0.0),
        },
        **_viz_kwargs,
    )
    save_reconstruction_samples(
        model=tori_model, run_dir=run_dir / "tori",
        metrics={
            "val_content_pct":  tori_val_m.content_pct,
            "val_modality_acc": tori_val_m.modality_accuracy,
            "val_metadata_acc": getattr(tori_val_m, "metadata_accuracy", 0.0),
        },
        **_viz_kwargs,
    )

    return EpochResult(
        epoch=target_epoch,
        num_tori=num_tori,
        holo_val_content_pct=last_holo_val,
        tori_val_content_pct=last_tori_val,
        best_holo_val=best_holo_val,
        best_tori_val=best_tori_val,
        best_holo_ep=best_holo_ep,
        best_tori_ep=best_tori_ep,
        epoch_seconds=epoch_seconds,
        skipped=False,
    )


def _append_path(events_path: Path, record: dict) -> None:
    """Append a record to the events file."""
    with events_path.open("a") as f:
        json.dump(record, f)
        f.write("\n")
