from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from torch import Tensor, nn

from adaptive_layers.config import GraphConfig, GroupingConfig
from adaptive_layers.model import PopUpGraphModel

from uhe.config import ToriCountConfig, UHEConfig
from uhe.io_utils import atomic_torch_save, atomic_write_json
from uhe.overseer import load_sweep_records


@dataclass
class ToriCountSignal:
    epoch: int
    num_tori: int
    holo_content_pct: float
    tori_content_pct: float
    tori_advantage_pp: float
    epoch_seconds: float = 0.0


class ToriCountMetaNetwork(nn.Module):
    """PopUpGraph meta-network that predicts a continuous TORI count."""

    input_dim = 7

    def __init__(self, config: ToriCountConfig) -> None:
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
            num_classes=1,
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

    def recommend_count(self, signal: ToriCountSignal) -> dict[str, Any]:
        with torch.no_grad():
            raw = float(self(signal_features(signal, self.config)).squeeze().item())
        count = denormalize_count(raw, self.config)
        return {
            "epoch": signal.epoch,
            "num_tori": signal.num_tori,
            "active": True,
            "predicted_count": count,
            "predicted_log_position": raw,
            "signals": asdict(signal),
        }


def load_best_tori_count(config: ToriCountConfig, output_dir: Path) -> ToriCountMetaNetwork:
    model = ToriCountMetaNetwork(config)
    ckpt = output_dir / "tori_count_best.pt"
    if ckpt.exists():
        try:
            state = torch.load(ckpt, map_location="cpu", weights_only=False)
            model.load_state_dict(state.get("state_dict", state), strict=False)
        except Exception:
            pass
    return model


def _load_persistent_tori_count(
    config: ToriCountConfig,
    output_dir: Path,
) -> tuple[ToriCountMetaNetwork, torch.optim.Optimizer, dict[str, Any] | None]:
    prior_config, prior_state, prior_opt_state, prior_best = _load_prior_tori_count_seed(output_dir, config)
    model = ToriCountMetaNetwork(prior_config)
    if prior_state is not None:
        model.load_state_dict(prior_state, strict=False)
    opt = torch.optim.AdamW(model.parameters(), lr=prior_config.learning_rate)
    if prior_opt_state is not None:
        try:
            opt.load_state_dict(prior_opt_state)
        except ValueError:
            pass
    return model, opt, prior_best


def _save_persistent_tori_count(
    model: ToriCountMetaNetwork,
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
        output_dir / "tori_count_best.pt",
    )
    atomic_write_json(output_dir / "tori_count_best_result.json", result, indent=2)


def train_tori_count_from_batch(
    config: UHEConfig,
    output_dir: Path,
    *,
    signal: ToriCountSignal,
    batch: int,
    total_batches: int,
) -> dict[str, Any]:
    """Train the persistent TORI-count meta-network once from a TORI batch."""
    output_dir.mkdir(parents=True, exist_ok=True)
    model, opt, prior_best = _load_persistent_tori_count(config.tori_count, output_dir)
    x = signal_features(signal, model.config)
    y = torch.tensor([[normalize_count(signal.num_tori, model.config)]], dtype=torch.float32)
    pred = model(x)
    loss = F.mse_loss(pred, y)
    opt.zero_grad(set_to_none=True)
    loss.backward()
    opt.step()

    with torch.no_grad():
        predicted_count = denormalize_count(float(model(x).squeeze().item()), model.config)
    prior_steps = int((prior_best or {}).get("persistent_train_steps", 0))
    result = {
        "persistent": True,
        "source": "live_batch",
        "epoch": signal.epoch,
        "num_tori": signal.num_tori,
        "batch": batch,
        "total_batches": total_batches,
        "prediction_loss": float(loss.detach().item()),
        "predicted_count": predicted_count,
        "selected_result": asdict(signal),
        "persistent_train_steps": prior_steps + 1,
        "network_settings": asdict(model.config),
    }
    with (output_dir / "tori_count_live_training.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(result) + "\n")
    _save_persistent_tori_count(model, opt, output_dir, result)
    return result


def train_tori_count_multi_run(
    config: UHEConfig,
    sweep_root: Path,
    output_dir: Path,
    *,
    live: bool = False,
) -> dict[str, Any]:
    """Train the persistent TORI-count meta-network more on sweep records."""
    records = load_sweep_records(sweep_root)
    if not records:
        raise RuntimeError(f"No completed sweep records found under {sweep_root}.")
    output_dir.mkdir(parents=True, exist_ok=True)

    x, y, best_record = tori_count_training_tensors(records, config.tori_count)
    prior_config, prior_state, prior_opt_state, prior_best = _load_prior_tori_count_seed(output_dir, config.tori_count)
    base_epochs = config.tori_count.live_training_epochs if live else config.tori_count.training_epochs
    epochs = _adaptive_meta_epochs(
        base_epochs,
        records=records,
        target_score=config.overseer.target_content_pct,
        prior_best=prior_best,
    )

    model = ToriCountMetaNetwork(prior_config)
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

    result = evaluate_tori_count_candidate(model, records, x, y, prior_config)
    prior_steps = int((prior_best or {}).get("persistent_train_steps", 0))
    result["persistent"] = True
    result["adaptive_training_epochs"] = epochs
    result["base_training_epochs"] = base_epochs
    result["persistent_train_steps"] = prior_steps + epochs
    result["candidate_settings"] = asdict(prior_config)
    result["network_settings"] = asdict(prior_config)
    result["best_available_tested_result"] = best_record
    with (output_dir / "tori_count_training.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(result) + "\n")

    atomic_torch_save(
        {
            "state_dict": {k: v.detach().clone() for k, v in model.state_dict().items()},
            "optimizer_state": opt.state_dict(),
            "config": prior_config,
            "best": result,
        },
        output_dir / "tori_count_best.pt",
    )
    atomic_write_json(output_dir / "tori_count_best_result.json", result, indent=2)
    return result


def _load_prior_tori_count_seed(
    output_dir: Path,
    fallback: ToriCountConfig,
) -> tuple[ToriCountConfig, dict[str, Tensor] | None, dict[str, Any] | None, dict[str, Any] | None]:
    ckpt = output_dir / "tori_count_best.pt"
    if not ckpt.exists():
        return fallback, None, None, None
    try:
        state = torch.load(ckpt, map_location="cpu", weights_only=False)
        prior_config = state.get("config", fallback)
        if not isinstance(prior_config, ToriCountConfig):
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


def record_tori_count_recommendation(config: UHEConfig, run_dir: Path, signal: ToriCountSignal) -> None:
    model = load_best_tori_count(config.tori_count, run_dir.parent / "tori_count")
    record = model.recommend_count(signal)
    with (run_dir / "tori_count_recommendations.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def train_tori_count_live(config: UHEConfig, sweep_root: Path) -> dict[str, Any] | None:
    try:
        return train_tori_count_multi_run(config, sweep_root, sweep_root / "tori_count", live=True)
    except RuntimeError:
        return None


def mutate_tori_count_config(base: ToriCountConfig, run_idx: int) -> ToriCountConfig:
    if run_idx == 0:
        return base
    wave = math.sin(run_idx * 1.61803398875)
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
        learning_rate=max(1e-5, base.learning_rate * (1.0 + 0.35 * wave)),
    )


def tori_count_training_tensors(
    records: list[dict[str, Any]],
    config: ToriCountConfig,
) -> tuple[Tensor, Tensor, dict[str, Any]]:
    best_record = max(records, key=lambda r: r.get("tori_val_content_pct", 0.0))
    best_count = int(best_record.get("num_tori", config.min_count))
    target = normalize_count(best_count, config)
    signals = [_record_to_signal(r) for r in records]
    x = torch.cat([signal_features(s, config) for s in signals], dim=0)
    y = torch.full((len(signals), 1), target, dtype=torch.float32)
    return x, y, best_record


def evaluate_tori_count_candidate(
    model: ToriCountMetaNetwork,
    records: list[dict[str, Any]],
    x: Tensor,
    y: Tensor,
    config: ToriCountConfig,
) -> dict[str, Any]:
    with torch.no_grad():
        pred = model(x)
        loss = float(F.mse_loss(pred, y).item())
        predicted_count = denormalize_count(float(pred.mean().item()), config)
    selected = min(records, key=lambda r: abs(int(r.get("num_tori", 0)) - predicted_count))
    return {
        "tested_score": float(selected.get("tori_val_content_pct", 0.0)),
        "prediction_loss": loss,
        "predicted_count": predicted_count,
        "selected_result": selected,
    }


def signal_features(signal: ToriCountSignal, config: ToriCountConfig) -> Tensor:
    count_norm = normalize_count(signal.num_tori, config)
    return torch.tensor([
        min(signal.epoch / 500.0, 1.0),
        min(signal.num_tori / max(1.0, float(config.max_count)), 1.0),
        count_norm,
        signal.holo_content_pct,
        signal.tori_content_pct,
        max(-1.0, min(1.0, signal.tori_advantage_pp / 100.0)),
        min(signal.epoch_seconds / 3600.0, 1.0),
    ], dtype=torch.float32).unsqueeze(0)


def normalize_count(count: int, config: ToriCountConfig) -> float:
    lo = math.log2(max(1, config.min_count))
    hi = math.log2(max(config.min_count + 1, config.max_count))
    value = math.log2(max(config.min_count, min(config.max_count, int(count))))
    return float((value - lo) / max(1e-6, hi - lo))


def denormalize_count(value: float, config: ToriCountConfig) -> int:
    lo = math.log2(max(1, config.min_count))
    hi = math.log2(max(config.min_count + 1, config.max_count))
    raw = 2 ** (lo + max(0.0, min(1.0, value)) * (hi - lo))
    return max(config.min_count, min(config.max_count, int(round(raw))))


def _record_to_signal(record: dict[str, Any]) -> ToriCountSignal:
    return ToriCountSignal(
        epoch=int(record.get("epoch", 0)),
        num_tori=int(record.get("num_tori", 0)),
        holo_content_pct=float(record.get("holo_val_content_pct", 0.0)),
        tori_content_pct=float(record.get("tori_val_content_pct", 0.0)),
        tori_advantage_pp=float(record.get("tori_advantage_pp", 0.0)),
        epoch_seconds=float(record.get("epoch_seconds", 0.0)),
    )
