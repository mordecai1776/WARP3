from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from adaptive_layers.config import ExperimentConfig, load_config, save_config
from adaptive_layers.utils import append_jsonl, append_jsonl_many, ensure_dir, now_stamp, write_json


@dataclass(frozen=True, slots=True)
class RunPaths:
    run_dir: Path
    checkpoints_dir: Path
    config_path: Path
    metrics_path: Path
    progress_path: Path
    events_path: Path
    summary_path: Path
    report_path: Path
    best_checkpoint_path: Path


def create_run_paths(output_root: str | Path, experiment_name: str) -> RunPaths:
    run_name = f"{now_stamp()}-{experiment_name}"
    run_dir = ensure_dir(Path(output_root) / run_name)
    checkpoints_dir = ensure_dir(run_dir / "checkpoints")
    return RunPaths(
        run_dir=run_dir,
        checkpoints_dir=checkpoints_dir,
        config_path=run_dir / "config.toml",
        metrics_path=run_dir / "metrics.jsonl",
        progress_path=run_dir / "progress.jsonl",
        events_path=run_dir / "events.jsonl",
        summary_path=run_dir / "summary.json",
        report_path=run_dir / "report.md",
        best_checkpoint_path=checkpoints_dir / "best.pt",
    )


def initialize_run(paths: RunPaths, config: ExperimentConfig) -> None:
    save_config(config, paths.config_path)


def log_metric(paths: RunPaths, payload: dict[str, Any]) -> None:
    append_jsonl(paths.metrics_path, payload)


def log_event(paths: RunPaths, payload: dict[str, Any]) -> None:
    append_jsonl(paths.events_path, payload)


def log_events(paths: RunPaths, payloads: list[dict[str, Any]]) -> None:
    append_jsonl_many(paths.events_path, payloads)


def log_progress(paths: RunPaths, payload: dict[str, Any]) -> None:
    append_jsonl(paths.progress_path, payload)


def write_summary(paths: RunPaths, payload: dict[str, Any]) -> None:
    write_json(paths.summary_path, payload)


def write_report(paths: RunPaths, payload: dict[str, Any]) -> None:
    epochs_run = payload.get("epochs_run", payload.get("epochs", "?"))
    epochs_total = payload.get("epochs", "?")
    early_stopped = payload.get("early_stopped", False)
    stopped_label = f" (early stopped at epoch {epochs_run})" if early_stopped else ""
    max_net_pressure = payload.get("max_net_pressure", None)
    min_gap_to_fire = payload.get("min_gap_to_fire", None)
    lines = [
        "# Experiment Report",
        "",
        f"- Run directory: `{paths.run_dir.name}`",
        f"- Experiment: `{payload['experiment_name']}`",
        f"- Dataset: `{payload['dataset']}`",
        f"- Epochs: `{epochs_run}` / `{epochs_total}`{stopped_label}",
        f"- Best validation accuracy: `{payload['best_val_accuracy']:.4f}`",
        f"- Test accuracy: `{payload['test_accuracy']:.4f}`",
        f"- Total parameters: `{payload['parameter_count']}`",
        "- Active parameters: "
        f"`{payload.get('active_parameter_count', payload['parameter_count'])}`",
        f"- Active nodes: `{payload.get('active_nodes', 0)}`",
        f"- Active groups: `{payload.get('active_groups', 0)}`",
        f"- Active levels: `{payload.get('active_levels', 0)}`",
        f"- Forward FLOPs per sample: `{payload['forward_flops_per_sample']}`",
    ]
    if max_net_pressure is not None:
        lines.append(f"- Max net pressure: `{max_net_pressure:.4f}`")
    if min_gap_to_fire is not None and min_gap_to_fire != float("inf"):
        lines.append(f"- Min gap to fire: `{min_gap_to_fire:.4f}`")
    lines += [
        "",
        "## Artifacts",
        "",
        "- `config.toml`",
        "- `metrics.jsonl`",
        "- `progress.jsonl`",
        "- `events.jsonl`",
        "- `summary.json`",
        "- `checkpoints/best.pt`",
        "",
    ]
    paths.report_path.write_text("\n".join(lines), encoding="utf-8")


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    target = Path(path)
    if not target.exists():
        return []
    try:
        text = target.read_text(encoding="utf-8-sig")
    except PermissionError:
        # File is locked by the training subprocess — return whatever we have so far.
        return []
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                # Partial last line written mid-flush — skip it.
                pass
    return rows


def load_metrics_frame(path: str | Path) -> pd.DataFrame:
    rows = read_jsonl(path)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


def load_jsonl_frame(path: str | Path) -> pd.DataFrame:
    return load_metrics_frame(path)


def scan_run_summaries(root: str | Path) -> list[dict[str, Any]]:
    run_root = Path(root)
    if not run_root.exists():
        return []

    summaries: list[dict[str, Any]] = []
    for run_dir in sorted((path for path in run_root.iterdir() if path.is_dir()), reverse=True):
        summary_path = run_dir / "summary.json"
        config_path = run_dir / "config.toml"
        metrics_path = run_dir / "metrics.jsonl"
        progress_path = run_dir / "progress.jsonl"
        if summary_path.exists():
            payload = json.loads(summary_path.read_text(encoding="utf-8-sig"))
        elif config_path.exists():
            config = load_config(config_path)
            metrics = load_jsonl_frame(metrics_path)
            progress = load_jsonl_frame(progress_path)
            latest_metrics = metrics.iloc[-1].to_dict() if not metrics.empty else {}
            latest_progress = progress.iloc[-1].to_dict() if not progress.empty else {}
            payload = {
                "experiment_name": config.experiment_name,
                "dataset": config.data.dataset,
                "best_epoch": int(metrics.loc[metrics["val_accuracy"].idxmax(), "epoch"])
                if not metrics.empty and "val_accuracy" in metrics
                else 0,
                "best_val_accuracy": float(metrics["val_accuracy"].max())
                if not metrics.empty and "val_accuracy" in metrics
                else 0.0,
                "test_accuracy": 0.0,
                "test_loss": 0.0,
                "parameter_count": int(latest_metrics.get("parameter_count", 0))
                if latest_metrics
                else 0,
                "active_parameter_count": int(latest_metrics.get("active_parameter_count", 0))
                if latest_metrics
                else 0,
                "forward_flops_per_sample": int(latest_metrics.get("forward_flops_per_sample", 0)),
                "run_seconds": float(metrics["epoch_seconds"].sum())
                if "epoch_seconds" in metrics
                else 0.0,
                "adaptive_enabled": bool(config.adaptive.enabled),
                "grow_events": int(latest_metrics.get("grow_events", 0)) if latest_metrics else 0,
                "drop_events": int(latest_metrics.get("drop_events", 0)) if latest_metrics else 0,
                "split_events": int(latest_metrics.get("split_events", 0)) if latest_metrics else 0,
                "merge_events": int(latest_metrics.get("merge_events", 0)) if latest_metrics else 0,
                "max_net_pressure_epoch": (
                    float(latest_metrics.get("max_net_pressure_epoch", 0.0))
                    if latest_metrics
                    else 0.0
                ),
                "active_nodes": int(latest_metrics.get("active_nodes", 0)) if latest_metrics else 0,
                "active_groups": int(latest_metrics.get("active_groups", 0))
                if latest_metrics
                else 0,
                "active_levels": int(latest_metrics.get("active_levels", 0))
                if latest_metrics
                else 0,
                "status": "running" if metrics_path.exists() else "configured",
                "last_epoch": int(latest_metrics.get("epoch", 0)),
            }
            if payload["status"] == "configured" and progress_path.exists():
                payload["status"] = "running"
            if payload.get("last_epoch", 0) == 0 and latest_progress:
                payload["last_epoch"] = int(latest_progress.get("epoch", 0))
        else:
            continue
        payload["run_dir"] = str(run_dir)
        payload["run_name"] = run_dir.name
        payload.setdefault("status", "completed")
        payload.setdefault("last_epoch", payload.get("best_epoch", 0))
        summaries.append(payload)
    return summaries
