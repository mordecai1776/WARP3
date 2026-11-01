from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from dataclasses import replace
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from torch import Tensor, nn

from adaptive_layers.config import GraphConfig, GroupingConfig
from adaptive_layers.model import PopUpGraphModel

from uhe.config import OverseerConfig, UHEConfig
from uhe.io_utils import atomic_torch_save, atomic_write_json


@dataclass
class OverseerSignal:
    epoch: int
    num_tori: int
    holo_content_pct: float
    tori_content_pct: float
    holo_metadata_acc: float
    tori_metadata_acc: float
    holo_modality_acc: float
    tori_modality_acc: float
    epoch_seconds: float


class RefinementOverseerNetwork(nn.Module):
    """PopUpGraph overseer for network-setting refinement.

    This is a main-network style module: an adaptive PopUpGraph backbone with
    an identity feature stem and a 4-value refinement head. It trains on prior
    tested runs, but live training only consumes the best tested result saved
    by the multi-run overseer harness.
    """

    input_dim = 9
    output_dim = 7

    def __init__(self, config: OverseerConfig) -> None:
        super().__init__()
        self.config = config
        graph_cfg = GraphConfig(
            node_bank_size=config.node_bank_size,
            initial_active_nodes=config.initial_active_nodes,
            max_nodes=config.max_nodes,
            max_levels=config.max_levels,
            push_node_strategy="first_member",
            connectivity_mode="previous_groups_only",
            test_level_limits=[config.max_levels],
        )
        self.backbone = PopUpGraphModel(
            stage_widths=[config.hidden_dim],
            stage_blocks=[1],
            num_classes=self.output_dim,
            dropout=0.0,
            graph_config=graph_cfg,
            grouping_config=GroupingConfig(),
        )
        self.backbone.features = nn.Identity()
        self.backbone.feature_dim = self.input_dim
        self.backbone.level_zero = nn.Linear(self.input_dim, config.node_bank_size)
        nn.init.kaiming_uniform_(self.backbone.level_zero.weight, a=5**0.5)
        nn.init.zeros_(self.backbone.level_zero.bias)

    def forward(self, features: Tensor) -> Tensor:
        return torch.sigmoid(self.backbone(features))

    def recommend(self, signal: OverseerSignal) -> dict[str, object]:
        features = signal_features(signal)
        raw = self(features).squeeze(0)
        smooth = heuristic_pressures(signal, self.config)
        lr_scale = self.config.min_lr_scale + (
            self.config.max_lr_scale - self.config.min_lr_scale
        ) * smooth["lr"]
        return {
            "epoch": signal.epoch,
            "num_tori": signal.num_tori,
            "active": True,
            "network_pressures": {
                "lr": float(raw[0].item()),
                "metadata": float(raw[1].item()),
                "capacity": float(raw[2].item()),
                "stability": float(raw[3].item()),
                "batch": float(raw[4].item()),
                "items": float(raw[5].item()),
                "noise": float(raw[6].item()),
            },
            "smooth_pressures": smooth,
            "recommendations": {
                "learning_rate_scale": lr_scale,
                "metadata_weight_scale": 1.0 + smooth["metadata"] * 0.5,
                "content_weight_scale": 1.0 + max(0.0, self.config.target_content_pct - signal.tori_content_pct),
                "batch_size_scale": 0.75 + smooth["batch"] * 0.75,
                "epoch_samples_scale": 0.80 + smooth["items"] * 0.70,
                "noise_ceiling_scale": 0.75 + smooth["noise"] * 0.75,
                "consider_more_capacity": smooth["capacity"] > 0.70,
                "consider_shorter_epoch": smooth["stability"] > 0.70,
            },
            "signals": asdict(signal),
        }


def load_best_overseer(config: OverseerConfig, output_dir: Path) -> RefinementOverseerNetwork:
    model = RefinementOverseerNetwork(config)
    ckpt = output_dir / "overseer_best.pt"
    if ckpt.exists():
        try:
            state = torch.load(ckpt, map_location="cpu", weights_only=False)
            model.load_state_dict(state.get("state_dict", state), strict=False)
        except Exception:
            pass
    return model


def _load_persistent_overseer(
    config: OverseerConfig,
    output_dir: Path,
) -> tuple[RefinementOverseerNetwork, torch.optim.Optimizer, dict[str, Any] | None]:
    prior_config, prior_state, prior_opt_state, prior_best = _load_prior_overseer_seed(output_dir, config)
    model = RefinementOverseerNetwork(prior_config)
    if prior_state is not None:
        model.load_state_dict(prior_state, strict=False)
    opt = torch.optim.AdamW(model.parameters(), lr=prior_config.learning_rate)
    if prior_opt_state is not None:
        try:
            opt.load_state_dict(prior_opt_state)
        except ValueError:
            pass
    return model, opt, prior_best


def _save_persistent_overseer(
    model: RefinementOverseerNetwork,
    opt: torch.optim.Optimizer,
    output_dir: Path,
    result: dict[str, Any],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    atomic_torch_save(
        {
            "state_dict": {k: v.detach().clone() for k, v in model.state_dict().items()},
            "optimizer_state": opt.state_dict(),
            "config": model.config,
            "best": result,
        },
        output_dir / "overseer_best.pt",
    )
    atomic_write_json(output_dir / "overseer_best_result.json", result, indent=2)


def train_global_overseer_from_batch(
    config: UHEConfig,
    output_dir: Path,
    *,
    modality_logits: Tensor,
    metadata_pred: Tensor,
    content_pred: Tensor,
    modality_target: Tensor,
    metadata_target: Tensor,
    content_target: Tensor,
    content_mask: Tensor,
    model_label: str,
    epoch: int,
    num_tori: int,
    batch: int,
    total_batches: int,
) -> dict[str, Any]:
    """Train the persistent global overseer once from the current model batch."""
    output_dir.mkdir(parents=True, exist_ok=True)
    model, opt, prior_best = _load_persistent_overseer(config.overseer, output_dir)
    feature, target = _live_overseer_tensors(
        modality_logits=modality_logits.detach().cpu(),
        metadata_pred=metadata_pred.detach().cpu(),
        content_pred=content_pred.detach().cpu(),
        modality_target=modality_target.detach().cpu(),
        metadata_target=metadata_target.detach().cpu(),
        content_target=content_target.detach().cpu(),
        content_mask=content_mask.detach().cpu(),
    )
    pred = model(feature)
    loss = F.mse_loss(pred, target)
    opt.zero_grad(set_to_none=True)
    loss.backward()
    opt.step()

    prior_steps = int((prior_best or {}).get("persistent_train_steps", 0))
    with torch.no_grad():
        content_pct = float(feature[0, 0].item())
        metadata_acc = float(feature[0, 3].item())
        modality_acc = float(feature[0, 5].item())
    result = {
        "persistent": True,
        "source": "live_batch",
        "model_label": model_label,
        "epoch": epoch,
        "num_tori": num_tori,
        "batch": batch,
        "total_batches": total_batches,
        "batch_content_pct": content_pct,
        "batch_metadata_acc": metadata_acc,
        "batch_modality_acc": modality_acc,
        "prediction_loss": float(loss.detach().item()),
        "persistent_train_steps": prior_steps + 1,
        "network_settings": asdict(model.config),
    }
    with (output_dir / "overseer_live_training.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(result) + "\n")
    _save_persistent_overseer(model, opt, output_dir, result)
    return result


def attach_overseer_network(
    popup: PopUpGraphModel,
    config: OverseerConfig | None = None,
) -> PopUpGraphModel:
    """Attach the shared overseer network to a newly-created PopUpGraphModel.

    The overseer is present on every new popup network and trains live from the
    same tested reconstruction signals as the parent network.
    """
    overseer = RefinementOverseerNetwork(config or OverseerConfig())
    overseer.requires_grad_(True)
    popup.overseer_network = overseer
    return popup


def live_overseer_loss(
    model: nn.Module,
    *,
    modality_logits: Tensor,
    metadata_pred: Tensor,
    content_pred: Tensor,
    modality_target: Tensor,
    metadata_target: Tensor,
    content_target: Tensor,
    content_mask: Tensor,
) -> Tensor:
    """Train every attached overseer from the current batch's tested signals."""
    overseers = [
        module.overseer_network
        for module in model.modules()
        if hasattr(module, "overseer_network")
    ]
    if not overseers:
        return content_pred.new_zeros(())

    feature, target = _live_overseer_tensors(
        modality_logits=modality_logits,
        metadata_pred=metadata_pred,
        content_pred=content_pred,
        modality_target=modality_target,
        metadata_target=metadata_target,
        content_target=content_target,
        content_mask=content_mask,
    )

    losses = []
    for overseer in overseers:
        pred = overseer(feature)
        losses.append(F.mse_loss(pred, target))
    return torch.stack(losses).mean()


def main_model_parameters(model: nn.Module) -> list[nn.Parameter]:
    """Return trainable parameters that are not owned by live meta-networks."""
    return [
        param
        for name, param in model.named_parameters()
        if param.requires_grad and ".overseer_network." not in name
    ]


def train_overseers_independent(
    model: nn.Module,
    *,
    modality_logits: Tensor,
    metadata_pred: Tensor,
    content_pred: Tensor,
    modality_target: Tensor,
    metadata_target: Tensor,
    content_target: Tensor,
    content_mask: Tensor,
) -> Tensor:
    """Run independent optimizer steps for every attached overseer network."""
    overseers = [
        module.overseer_network
        for module in model.modules()
        if hasattr(module, "overseer_network")
    ]
    if not overseers:
        return content_pred.new_zeros(())

    feature, target = _live_overseer_tensors(
        modality_logits=modality_logits,
        metadata_pred=metadata_pred,
        content_pred=content_pred,
        modality_target=modality_target,
        metadata_target=metadata_target,
        content_target=content_target,
        content_mask=content_mask,
    )

    losses = []
    for overseer in overseers:
        opt = getattr(overseer, "_independent_optimizer", None)
        if opt is None:
            opt = torch.optim.AdamW(overseer.parameters(), lr=overseer.config.learning_rate)
            setattr(overseer, "_independent_optimizer", opt)
        pred = overseer(feature)
        loss = F.mse_loss(pred, target)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        losses.append(loss.detach())
    return torch.stack(losses).mean()


def live_overseer_adjustment(
    model: nn.Module,
    *,
    modality_logits: Tensor,
    metadata_pred: Tensor,
    content_pred: Tensor,
    modality_target: Tensor,
    metadata_target: Tensor,
    content_target: Tensor,
    content_mask: Tensor,
) -> dict[str, float] | None:
    overseers = [
        module.overseer_network
        for module in model.modules()
        if hasattr(module, "overseer_network")
    ]
    if not overseers:
        return None

    feature, _ = _live_overseer_tensors(
        modality_logits=modality_logits,
        metadata_pred=metadata_pred,
        content_pred=content_pred,
        modality_target=modality_target,
        metadata_target=metadata_target,
        content_target=content_target,
        content_mask=content_mask,
    )
    with torch.no_grad():
        pred = torch.stack([overseer(feature) for overseer in overseers]).mean(dim=0).squeeze(0)
    cfg = getattr(overseers[0], "config", OverseerConfig())
    lr_scale = cfg.min_lr_scale + (cfg.max_lr_scale - cfg.min_lr_scale) * float(pred[0].item())
    return {
        "learning_rate_scale": max(cfg.min_lr_scale, min(cfg.max_lr_scale, lr_scale)),
        "metadata_pressure": float(pred[1].item()),
        "capacity_pressure": float(pred[2].item()),
        "stability_pressure": float(pred[3].item()),
    }


def apply_optimizer_adjustment(optimizer: Any, adjustment: dict[str, float] | None) -> None:
    if not adjustment:
        return
    scale = float(adjustment.get("learning_rate_scale", 1.0))
    for group in optimizer.param_groups:
        base_lr = group.setdefault("meta_base_lr", group["lr"])
        target_lr = base_lr * scale
        current_lr = group["lr"]
        max_step = max(base_lr * 0.05, 1e-8)
        group["lr"] = max(current_lr - max_step, min(current_lr + max_step, target_lr))


def _live_overseer_tensors(
    *,
    modality_logits: Tensor,
    metadata_pred: Tensor,
    content_pred: Tensor,
    modality_target: Tensor,
    metadata_target: Tensor,
    content_target: Tensor,
    content_mask: Tensor,
) -> tuple[Tensor, Tensor]:
    with torch.no_grad():
        if content_pred.dim() == 3:
            content_pred = content_pred[:, -1]
        mask = content_mask.float()
        content_mse = (((content_pred - content_target) ** 2) * mask).sum() / mask.sum().clamp(min=1.0)
        content_pct = (
            (((content_pred - content_target).abs() <= 0.05).float() * mask).sum(dim=-1)
            / mask.sum(dim=-1).clamp(min=1.0)
        ).mean()
        modality_acc = (modality_logits.argmax(dim=-1) == modality_target).float().mean()
        metadata_acc = ((metadata_pred - metadata_target).abs() <= 0.05).float().mean()
        feature = torch.stack([
            content_pct,
            content_pct,
            torch.zeros_like(content_pct),
            metadata_acc,
            metadata_acc,
            modality_acc,
            modality_acc,
            content_mse.clamp(max=1.0),
            torch.zeros_like(content_pct),
        ]).unsqueeze(0).to(content_pred.device)
        target = torch.stack([
            (1.0 - content_pct).clamp(0.0, 1.0),
            (1.0 - metadata_acc).clamp(0.0, 1.0),
            content_mse.clamp(0.0, 1.0),
            content_pct.clamp(0.0, 1.0),
            (1.0 - content_mse.clamp(0.0, 1.0)),
            (1.0 - content_pct).clamp(0.0, 1.0),
            content_mse.clamp(0.0, 1.0),
        ]).unsqueeze(0).to(content_pred.device)
    return feature.float(), target.float()


def apply_training_shape_adjustment(
    config: UHEConfig,
    signal: OverseerSignal,
    run_dir: Path | None = None,
) -> dict[str, Any]:
    base_dir = Path(config.output.root) if run_dir is None else (
        run_dir.parent if run_dir.name.startswith("tori_") else run_dir
    )
    overseer = load_best_overseer(config.overseer, base_dir / "overseer")
    record = overseer.recommend(signal)
    rec = record["recommendations"]

    old = {
        "batch_size": config.data.batch_size,
        "epoch_samples": config.data.epoch_samples,
        "noise_ceiling": config.train.noise_ceiling,
    }
    config.data.batch_size = _smooth_int(
        config.data.batch_size,
        int(round(config.data.batch_size * float(rec["batch_size_scale"]))),
        config.overseer.min_batch_size,
        config.overseer.max_batch_size,
    )
    config.data.epoch_samples = _smooth_int(
        config.data.epoch_samples,
        int(round(config.data.epoch_samples * float(rec["epoch_samples_scale"]))),
        config.overseer.min_epoch_samples,
        config.overseer.max_epoch_samples,
    )
    config.train.noise_ceiling = _smooth_float(
        config.train.noise_ceiling,
        config.train.noise_ceiling * float(rec["noise_ceiling_scale"]),
        config.overseer.min_noise_ceiling,
        config.overseer.max_noise_ceiling,
        max_step=0.01,
    )
    change = {
        "active": True,
        "old": old,
        "new": {
            "batch_size": config.data.batch_size,
            "epoch_samples": config.data.epoch_samples,
            "noise_ceiling": config.train.noise_ceiling,
        },
        "overseer": record,
    }
    if run_dir is not None:
        with (run_dir / "overseer_active_changes.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(change) + "\n")
    return change


def _smooth_int(current: int, target: int, lo: int, hi: int) -> int:
    target = max(lo, min(hi, target))
    step = max(1, int(round(max(1, current) * 0.10)))
    return max(lo, min(hi, max(current - step, min(current + step, target))))


def _smooth_float(current: float, target: float, lo: float, hi: float, *, max_step: float) -> float:
    target = max(lo, min(hi, target))
    return max(lo, min(hi, max(current - max_step, min(current + max_step, target))))


def record_overseer_recommendation(config: UHEConfig, run_dir: Path, signal: OverseerSignal) -> None:
    overseer = load_best_overseer(config.overseer, run_dir.parent / "overseer")
    record = overseer.recommend(signal)
    with (run_dir / "overseer_recommendations.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def load_sweep_records(sweep_root: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for comp in sorted(sweep_root.glob("tori_*/comparison.jsonl")):
        for line in comp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                rec["run_dir"] = str(comp.parent)
                records.append(rec)
    return records


def train_overseer_multi_run(
    config: UHEConfig,
    sweep_root: Path,
    output_dir: Path,
    *,
    live: bool = False,
) -> dict[str, Any]:
    """Train the persistent overseer network more on completed sweep records."""
    records = load_sweep_records(sweep_root)
    if not records:
        raise RuntimeError(f"No completed sweep records found under {sweep_root}.")
    output_dir.mkdir(parents=True, exist_ok=True)

    x, y = overseer_training_tensors(records)
    prior_config, prior_state, prior_opt_state, prior_best = _load_prior_overseer_seed(output_dir, config.overseer)
    base_epochs = config.overseer.live_training_epochs if live else config.overseer.training_epochs
    epochs = _adaptive_meta_epochs(
        base_epochs,
        records=records,
        target_score=config.overseer.target_content_pct,
        prior_best=prior_best,
    )

    model = RefinementOverseerNetwork(prior_config)
    if prior_state is not None:
        model.load_state_dict(prior_state, strict=False)
    opt = torch.optim.AdamW(model.parameters(), lr=prior_config.learning_rate)
    if prior_opt_state is not None:
        try:
            opt.load_state_dict(prior_opt_state)
        except ValueError:
            pass

    for _ in range(epochs):
        pred = model(x)
        loss = F.mse_loss(pred, y)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()

    result = evaluate_overseer_candidate(model, records, x, y)
    prior_steps = int((prior_best or {}).get("persistent_train_steps", 0))
    result["persistent"] = True
    result["adaptive_training_epochs"] = epochs
    result["base_training_epochs"] = base_epochs
    result["persistent_train_steps"] = prior_steps + epochs
    result["candidate_settings"] = asdict(prior_config)
    result["network_settings"] = asdict(prior_config)
    with (output_dir / "overseer_training.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(result) + "\n")

    atomic_torch_save(
        {
            "state_dict": {k: v.detach().clone() for k, v in model.state_dict().items()},
            "optimizer_state": opt.state_dict(),
            "config": prior_config,
            "best": result,
        },
        output_dir / "overseer_best.pt",
    )
    atomic_write_json(output_dir / "overseer_best_result.json", result, indent=2)
    return result


def _load_prior_overseer_seed(
    output_dir: Path,
    fallback: OverseerConfig,
) -> tuple[OverseerConfig, dict[str, Tensor] | None, dict[str, Any] | None, dict[str, Any] | None]:
    ckpt = output_dir / "overseer_best.pt"
    if not ckpt.exists():
        return fallback, None, None, None
    try:
        state = torch.load(ckpt, map_location="cpu", weights_only=False)
        prior_config = state.get("config", fallback)
        if not isinstance(prior_config, OverseerConfig):
            prior_config = fallback
        prior_state = state.get("state_dict")
        prior_opt_state = state.get("optimizer_state")
        prior_best = state.get("best")
        return (
            prior_config,
            prior_state,
            prior_opt_state if isinstance(prior_opt_state, dict) else None,
            prior_best if isinstance(prior_best, dict) else None,
        )
    except Exception:
        return fallback, None, None, None


def _adaptive_meta_epochs(
    base_epochs: int,
    *,
    records: list[dict[str, Any]],
    target_score: float,
    prior_best: dict[str, Any] | None,
) -> int:
    best_score = max(float(r.get("tori_val_content_pct", 0.0)) for r in records)
    target = max(1e-6, float(target_score))
    score_gap = max(0.0, target - best_score) / target
    prior_loss = float((prior_best or {}).get("prediction_loss", 0.0))
    multiplier = 1.0 + score_gap * 4.0 + prior_loss * 4.0
    return max(1, int(round(base_epochs * multiplier)))


def train_overseer_live(config: UHEConfig, sweep_root: Path) -> dict[str, Any] | None:
    try:
        return train_overseer_multi_run(config, sweep_root, sweep_root / "overseer", live=True)
    except RuntimeError:
        return None


def mutate_overseer_config(base: OverseerConfig, run_idx: int) -> OverseerConfig:
    """Smoothly vary the overseer's own settings for multi-instance testing."""
    if run_idx == 0:
        return base
    wave = math.sin(run_idx * 1.61803398875)
    lr_scale = 1.0 + 0.35 * wave
    hidden_options = [max(8, base.hidden_dim // 2), base.hidden_dim, base.hidden_dim * 2]
    bank_options = [max(16, base.node_bank_size // 2), base.node_bank_size, min(base.max_nodes, base.node_bank_size * 2)]
    hidden = hidden_options[run_idx % len(hidden_options)]
    bank = bank_options[(run_idx // len(hidden_options)) % len(bank_options)]
    active = max(4, min(bank, int(round(base.initial_active_nodes * (1.0 + 0.25 * wave)))))
    return replace(
        base,
        hidden_dim=hidden,
        node_bank_size=bank,
        initial_active_nodes=active,
        learning_rate=max(1e-5, base.learning_rate * lr_scale),
    )


def overseer_training_tensors(records: list[dict[str, Any]]) -> tuple[Tensor, Tensor]:
    signals = [_record_to_signal(r) for r in records]
    x = torch.cat([signal_features(s) for s in signals], dim=0)
    targets = []
    for s in signals:
        h = heuristic_pressures(s, OverseerConfig())
        quality = max(0.0, min(1.0, s.tori_content_pct))
        targets.append([h["lr"], h["metadata"], h["capacity"], quality, h["batch"], h["items"], h["noise"]])
    return x, torch.tensor(targets, dtype=torch.float32)


def evaluate_overseer_candidate(
    model: RefinementOverseerNetwork,
    records: list[dict[str, Any]],
    x: Tensor,
    y: Tensor,
) -> dict[str, Any]:
    with torch.no_grad():
        pred = model(x)
        loss = float(F.mse_loss(pred, y).item())
    best_tested = max(records, key=lambda r: r.get("tori_val_content_pct", 0.0))
    return {
        "tested_score": float(best_tested.get("tori_val_content_pct", 0.0)),
        "prediction_loss": loss,
        "selected_result": best_tested,
        "best_available_tested_result": best_tested,
        "uses_best_available": True,
    }


def signal_features(signal: OverseerSignal) -> Tensor:
    return torch.tensor([
        signal.holo_content_pct,
        signal.tori_content_pct,
        signal.tori_content_pct - signal.holo_content_pct,
        signal.holo_metadata_acc,
        signal.tori_metadata_acc,
        signal.holo_modality_acc,
        signal.tori_modality_acc,
        min(signal.epoch_seconds / 3600.0, 1.0),
        min(signal.num_tori / 512.0, 1.0),
    ], dtype=torch.float32).unsqueeze(0)


def heuristic_pressures(signal: OverseerSignal, config: OverseerConfig) -> dict[str, float]:
    content_gap = max(0.0, config.target_content_pct - signal.tori_content_pct)
    metadata_gap = max(0.0, config.target_metadata_acc - signal.tori_metadata_acc)
    tori_advantage = signal.tori_content_pct - signal.holo_content_pct
    return {
        "lr": float(torch.sigmoid(torch.tensor(content_gap * 6.0 - 1.5)).item()),
        "metadata": float(torch.sigmoid(torch.tensor(metadata_gap * 8.0 - 2.0)).item()),
        "capacity": float(torch.sigmoid(torch.tensor(content_gap * 5.0 - tori_advantage * 8.0)).item()),
        "stability": float(torch.sigmoid(torch.tensor((signal.epoch_seconds / 1800.0) - 1.0)).item()),
        "batch": float(torch.sigmoid(torch.tensor(tori_advantage * 10.0 - content_gap * 4.0)).item()),
        "items": float(torch.sigmoid(torch.tensor(content_gap * 5.0 + metadata_gap * 3.0 - 1.0)).item()),
        "noise": float(torch.sigmoid(torch.tensor(content_gap * 4.0 - tori_advantage * 4.0 - 1.0)).item()),
    }


def _record_to_signal(record: dict[str, Any]) -> OverseerSignal:
    return OverseerSignal(
        epoch=int(record.get("epoch", 0)),
        num_tori=int(record.get("num_tori", 0)),
        holo_content_pct=float(record.get("holo_val_content_pct", 0.0)),
        tori_content_pct=float(record.get("tori_val_content_pct", 0.0)),
        holo_metadata_acc=float(record.get("holo_metadata_acc", 0.0)),
        tori_metadata_acc=float(record.get("tori_metadata_acc", 0.0)),
        holo_modality_acc=float(record.get("holo_modality_acc", 1.0)),
        tori_modality_acc=float(record.get("tori_modality_acc", 1.0)),
        epoch_seconds=float(record.get("epoch_seconds", 0.0)),
    )
