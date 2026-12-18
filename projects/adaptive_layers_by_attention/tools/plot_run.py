"""Plot key training charts from a run directory.

Usage:
    python plot_run.py runs/<run-dir>
    python plot_run.py runs/<run-dir> --out plots/
"""

from __future__ import annotations

import argparse
import json
import tomllib
from pathlib import Path


def _load_jsonl(path: Path) -> list[dict]:
    lines = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                lines.append(json.loads(line))
    return lines


def plot_run(run_dir: Path, out_dir: Path | None) -> None:
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker

    metrics_path = run_dir / "metrics.jsonl"
    events_path = run_dir / "events.jsonl"

    if not metrics_path.exists():
        raise FileNotFoundError(f"No metrics.jsonl in {run_dir}")

    metrics = _load_jsonl(metrics_path)
    events = _load_jsonl(events_path) if events_path.exists() else []

    epochs = [m["epoch"] for m in metrics]
    train_acc = [m["train_accuracy"] * 100 for m in metrics]
    val_acc = [m["val_accuracy"] * 100 for m in metrics]
    train_loss = [m["train_loss"] for m in metrics]
    val_loss = [m["val_loss"] for m in metrics]
    active_nodes = [m.get("active_nodes", None) for m in metrics]
    active_levels = [m.get("active_levels", None) for m in metrics]

    # Per-epoch max and mean net_pressure from group_signal events
    pressure_max_by_epoch: dict[int, float] = {}
    pressure_sum_by_epoch: dict[int, float] = {}
    pressure_count_by_epoch: dict[int, int] = {}
    for ev in events:
        if ev.get("type") == "group_signal":
            ep = ev["epoch"]
            p = ev.get("net_pressure", 0.0)
            if p > pressure_max_by_epoch.get(ep, float("-inf")):
                pressure_max_by_epoch[ep] = p
            pressure_sum_by_epoch[ep] = pressure_sum_by_epoch.get(ep, 0.0) + p
            pressure_count_by_epoch[ep] = pressure_count_by_epoch.get(ep, 0) + 1

    pressure_epochs = sorted(pressure_max_by_epoch)
    pressure_values = [pressure_max_by_epoch[e] for e in pressure_epochs]
    pressure_mean_values = [
        pressure_sum_by_epoch[e] / pressure_count_by_epoch[e] for e in pressure_epochs
    ]

    # Structural edit events — include both in-epoch (edit_applied) and
    # rebuild-path (model_rebuilt) events so all actions appear as markers.
    structural_actions = {
        "create_node",
        "push_anchor_to_next_level",
        "retire_lowest_pressure_node_to_dead_pool",
        "merge_groups",
        "split_group",
    }
    structural_edits: list[dict] = [
        ev
        for ev in events
        if ev.get("type") in {"edit_applied", "model_rebuilt"}
        and ev.get("action") in structural_actions
    ]

    action_colors = {
        "create_node": "#2ca02c",
        "push_anchor_to_next_level": "#1f77b4",
        "retire_lowest_pressure_node_to_dead_pool": "#d62728",
        "merge_groups": "#ff7f0e",
        "split_group": "#9467bd",
    }
    action_labels = {
        "create_node": "Wake node",
        "push_anchor_to_next_level": "Push to next level",
        "retire_lowest_pressure_node_to_dead_pool": "Retire node",
        "merge_groups": "Merge groups",
        "split_group": "Split group",
    }

    # grow/drop/split/merge columns in metrics are cumulative running totals.
    # Use them directly for the topology panel; detect increases for vline markers.
    cum_grow = [m.get("grow_events", 0) for m in metrics]
    cum_drop = [m.get("drop_events", 0) for m in metrics]
    cum_split = [m.get("split_events", 0) for m in metrics]
    cum_merge = [m.get("merge_events", 0) for m in metrics]

    # Fallback for older runs that predate split/merge tracking: derive counts from events.jsonl.
    def _cum_from_events(action: str) -> list[int]:
        """Build a per-epoch cumulative count from model_rebuilt events."""
        counts_by_epoch: dict[int, int] = {}
        for ev in events:
            if ev.get("type") in {"edit_applied", "model_rebuilt"} and ev.get("action") == action:
                ep = ev.get("epoch", 0)
                counts_by_epoch[ep] = counts_by_epoch.get(ep, 0) + 1
        cumulative = 0
        result = []
        for ep in epochs:
            cumulative += counts_by_epoch.get(ep, 0)
            result.append(cumulative)
        return result

    if not any(cum_split) and events:
        cum_split = _cum_from_events("split_group")
    if not any(cum_merge) and events:
        cum_merge = _cum_from_events("merge_groups")

    # ── Load config thresholds ────────────────────────────────────────────
    config_path = run_dir / "config.toml"
    cfg: dict = {}
    if config_path.exists():
        with config_path.open("rb") as fh:
            cfg = tomllib.load(fh)
    wake_threshold: float | None = cfg.get("signals", {}).get("node_wake_threshold") or cfg.get(
        "automation", {}
    ).get("node_wake_threshold")
    promote_threshold: float | None = cfg.get("signals", {}).get("promote_threshold") or cfg.get(
        "automation", {}
    ).get("promote_threshold")
    retire_threshold: float | None = cfg.get("signals", {}).get("node_retire_threshold") or cfg.get(
        "automation", {}
    ).get("node_retire_threshold")
    model_mode: str = (
        cfg.get("adaptive", {}).get("mode")
        or cfg.get("graph", {}).get("mode")
        or cfg.get("model", {}).get("name")
        or "unknown"
    )
    dataset: str = cfg.get("data", {}).get("dataset", "")

    run_name = run_dir.name
    total_grow = cum_grow[-1] if cum_grow else 0
    total_drop = cum_drop[-1] if cum_drop else 0
    total_split = cum_split[-1] if cum_split else 0
    total_merge = cum_merge[-1] if cum_merge else 0
    subtitle_parts = [f"model: {model_mode}"]
    if dataset:
        subtitle_parts.append(f"dataset: {dataset}")
    edit_summary = (
        f"{total_grow} grow · {total_drop} retire · {total_split} split · {total_merge} merge"
    )
    subtitle_parts.append(f"structural edits: {edit_summary}")
    subtitle = "  |  ".join(subtitle_parts)

    fig, axes = plt.subplots(5, 1, figsize=(12, 18), sharex=True)
    fig.suptitle(run_name, fontsize=12, y=0.995, fontweight="bold")
    fig.text(0.5, 0.988, subtitle, ha="center", fontsize=9, color="#555555")

    # ── Panel 1: Accuracy ──────────────────────────────────────────────────
    ax = axes[0]
    ax.plot(epochs, train_acc, label="Train acc", color="#1f77b4", linewidth=1.5)
    ax.plot(epochs, val_acc, label="Val acc", color="#ff7f0e", linewidth=1.5)
    ax.set_title("Classification Accuracy", fontsize=10, loc="left", pad=4)
    ax.set_ylabel("Accuracy (%)")
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f%%"))
    ax.legend(loc="lower right", fontsize=9)
    ax.grid(True, linewidth=0.4, alpha=0.5)

    # Mark structural edits on accuracy panel
    _seen_labels: set[str] = set()
    for ev in structural_edits:
        ep = ev.get("epoch", 0)
        action = ev.get("action", "")
        color = action_colors.get(action, "gray")
        label = action_labels.get(action, action) if action not in _seen_labels else None
        ax.axvline(x=ep, color=color, linewidth=0.8, alpha=0.7, label=label)
        _seen_labels.add(action)
    if _seen_labels:
        handles, lbls = ax.get_legend_handles_labels()
        ax.legend(handles, lbls, loc="lower right", fontsize=8)

    # ── Panel 2: Loss ─────────────────────────────────────────────────────
    ax_loss = axes[1]
    ax_loss.plot(epochs, train_loss, label="Train loss", color="#1f77b4", linewidth=1.5)
    ax_loss.plot(epochs, val_loss, label="Val loss", color="#ff7f0e", linewidth=1.5)
    ax_loss.set_title("Training Loss", fontsize=10, loc="left", pad=4)
    ax_loss.set_ylabel("Loss")
    ax_loss.legend(loc="upper right", fontsize=9)
    ax_loss.grid(True, linewidth=0.4, alpha=0.5)

    # ── Panel 3: Network growth ───────────────────────────────────────────
    ax2 = axes[2]
    ax2.set_title(
        "Network Growth  (nodes left axis · depth right axis)", fontsize=10, loc="left", pad=4
    )
    valid_node_epochs = [e for e, n in zip(epochs, active_nodes) if n is not None]
    valid_nodes = [n for n in active_nodes if n is not None]
    if valid_node_epochs:
        ax2.plot(
            valid_node_epochs, valid_nodes, label="Active nodes", color="#2ca02c", linewidth=1.5
        )
    ax2.set_ylabel("Active nodes", color="#2ca02c")
    ax2.tick_params(axis="y", labelcolor="#2ca02c")
    ax2.grid(True, linewidth=0.4, alpha=0.5)

    valid_level_epochs = [e for e, l in zip(epochs, active_levels) if l is not None]
    valid_levels = [l for l in active_levels if l is not None]
    if valid_level_epochs:
        ax2b = ax2.twinx()
        ax2b.step(
            valid_level_epochs,
            valid_levels,
            label="Active levels",
            color="#9467bd",
            linewidth=1.2,
            where="post",
            linestyle="--",
        )
        ax2b.set_ylabel("Active levels", color="#9467bd")
        ax2b.tick_params(axis="y", labelcolor="#9467bd")
        ax2b.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
        level_max = max(valid_levels) if valid_levels else 1
        ax2b.set_ylim(0, level_max + 1)

    # Mark topology change epochs on the network growth panel using edge detection.
    prev_g = prev_d = prev_s = prev_mr = 0
    for ep, cg, cd, cs, cmr in zip(epochs, cum_grow, cum_drop, cum_split, cum_merge):
        if cg > prev_g:
            ax2.axvline(x=ep, color="#2ca02c", linewidth=0.8, alpha=0.6)
        if cd > prev_d:
            ax2.axvline(x=ep, color="#d62728", linewidth=0.8, alpha=0.6)
        if cs > prev_s:
            ax2.axvline(x=ep, color="#9467bd", linewidth=0.8, alpha=0.6)
        if cmr > prev_mr:
            ax2.axvline(x=ep, color="#ff7f0e", linewidth=0.8, alpha=0.6)
        prev_g, prev_d, prev_s, prev_mr = cg, cd, cs, cmr

    # ── Panel 4: Topology edits ───────────────────────────────────────────
    ax4 = axes[3]
    ax4.set_title(
        "Topology Edits  (grow=green · retire=red · split=purple · merge=orange)",
        fontsize=10,
        loc="left",
        pad=4,
    )
    ax4.step(
        epochs, cum_grow, label=f"Grow ({total_grow})", color="#2ca02c", linewidth=1.5, where="post"
    )
    ax4.step(
        epochs,
        cum_drop,
        label=f"Retire ({total_drop})",
        color="#d62728",
        linewidth=1.5,
        where="post",
        linestyle="--",
    )
    if any(s > 0 for s in cum_split):
        ax4.step(
            epochs,
            cum_split,
            label=f"Split ({total_split})",
            color="#9467bd",
            linewidth=1.5,
            where="post",
        )
    if any(m > 0 for m in cum_merge):
        ax4.step(
            epochs,
            cum_merge,
            label=f"Merge ({total_merge})",
            color="#ff7f0e",
            linewidth=1.5,
            where="post",
            linestyle=":",
        )
    ax4.set_ylabel("Cumulative count")
    ax4_top = max(
        max(cum_grow, default=0),
        max(cum_drop, default=0),
        max(cum_split, default=0),
        max(cum_merge, default=0),
        1,
    )
    ax4.set_ylim(bottom=0, top=ax4_top)
    ax4.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    ax4.legend(loc="upper left", fontsize=9)
    ax4.grid(True, linewidth=0.4, alpha=0.5)

    # ── Panel 5: Co-fire pressure ────────────────────────────────────────
    ax3 = axes[4]
    ax3.set_title(
        "Co-fire Group Pressure  (threshold lines show edit fire zones)",
        fontsize=10,
        loc="left",
        pad=4,
    )
    if pressure_epochs:
        ax3.plot(
            pressure_epochs,
            pressure_values,
            color="#8c564b",
            linewidth=1.2,
            label="Max net pressure",
        )
        ax3.plot(
            pressure_epochs,
            pressure_mean_values,
            color="#8c564b",
            linewidth=1.0,
            linestyle="--",
            alpha=0.6,
            label="Mean net pressure",
        )
        ax3.axhline(y=0, color="black", linewidth=0.6, linestyle="--", alpha=0.5)
        ax3.fill_between(
            pressure_epochs,
            0,
            pressure_mean_values,
            where=[p > 0 for p in pressure_mean_values],
            color="#2ca02c",
            alpha=0.15,
            label="Growth pressure (mean)",
        )
        ax3.fill_between(
            pressure_epochs,
            0,
            pressure_mean_values,
            where=[p < 0 for p in pressure_mean_values],
            color="#d62728",
            alpha=0.15,
            label="Shrink pressure (mean)",
        )
        if wake_threshold is not None:
            ax3.axhline(
                y=wake_threshold,
                color="#2ca02c",
                linewidth=1.0,
                linestyle=":",
                alpha=0.8,
                label=f"Wake threshold ({wake_threshold:.2f})",
            )
        if promote_threshold is not None:
            ax3.axhline(
                y=promote_threshold,
                color="#1f77b4",
                linewidth=1.0,
                linestyle=":",
                alpha=0.8,
                label=f"Promote threshold ({promote_threshold:.2f})",
            )
        if retire_threshold is not None:
            ax3.axhline(
                y=retire_threshold,
                color="#d62728",
                linewidth=1.0,
                linestyle=":",
                alpha=0.8,
                label=f"Retire threshold ({retire_threshold:.2f})",
            )
        ax3.legend(loc="upper right", fontsize=8)
    ax3.set_ylabel("Net pressure")
    ax3.set_xlabel("Epoch")
    ax3.grid(True, linewidth=0.4, alpha=0.5)

    plt.tight_layout()

    if out_dir is None:
        out_dir = run_dir

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "training_charts.png"
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved → {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot training charts from a run directory.")
    parser.add_argument("run_dir", type=Path, help="Path to a run directory")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        metavar="DIR",
        help="Output directory (default: same as run_dir)",
    )
    args = parser.parse_args()

    run_dir = args.run_dir.resolve()
    if not run_dir.is_dir():
        parser.error(f"Not a directory: {run_dir}")

    plot_run(run_dir, args.out)


if __name__ == "__main__":
    main()
