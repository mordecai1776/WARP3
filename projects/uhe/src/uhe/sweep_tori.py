# Path: APEX/UHE/src/uhe/sweep_tori.py
#
# Used by: cli.py
# Uses:    trainer_alternating.py, uhe/config.py
#
# Description:
#   Meta-guided tori runner. The TORI-count meta-network selects the next
#   num_tori value to train; the runner advances only that config by one epoch.
#   Re-running picks up from per-config checkpoints.
#
# User intention:
#   SMOOTH: only one selected config advances per controller step, so the
#     training path follows the meta-network instead of a fixed sweep order.
#   ADAPTIVE: start epoch is detected from existing checkpoints, so no config
#     ever has to restart from scratch if the sweep is interrupted.
#   CLEAN: each num_tori config writes exclusively to its own stable directory
#     under the sweep root -- no cross-contamination between configs.

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from uhe.config import UHEConfig
from uhe.io_utils import atomic_write_json
from uhe.overseer import train_overseer_live
from uhe.tori_count import train_tori_count_live
from uhe.trainer_alternating import EpochResult, alternate_train_one_epoch

_RUNNER_VERSION = "meta_selected_tori_v2"


def _read_epoch(run_dir: Path) -> int:
    """Return the last completed epoch for a config, or 0 if untrained."""
    txt = run_dir / "epoch.txt"
    if txt.exists():
        try:
            return int(txt.read_text().strip())
        except Exception:
            pass
    return 0


def _read_controller_step(sweep_root: Path) -> int:
    path = sweep_root / "controller_step.json"
    if not path.exists():
        return 0
    try:
        return int(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        return 0


def _existing_tori_values(sweep_root: Path) -> list[int]:
    values: set[int] = set()
    if sweep_root.exists():
        for run_dir in sweep_root.glob("tori_*"):
            try:
                values.add(int(run_dir.name.split("_")[1]))
            except (IndexError, ValueError):
                continue
    return sorted(v for v in values if v >= 1)


def _configured_and_existing_tori_values(configured: list[int], sweep_root: Path) -> list[int]:
    """Compatibility helper for tests/tools; the live runner does not walk it."""
    values = {int(v) for v in configured}
    values.update(_existing_tori_values(sweep_root))
    return sorted(v for v in values if v >= 1)


def run_tori_sweep(config: UHEConfig) -> None:
    """Meta-guided run: train the TORI count selected by the count controller.

    Each controller step:
      1. Train/update the TORI-count meta-network from completed run records.
      2. Select one num_tori value.
      3. Advance that value's holo+tori pair by one epoch.
      4. Train/update the overseer and TORI-count meta-network from the result.

    Existing tori_* folders remain valid training evidence, but the runner no
    longer walks through the configured list.

    Args:
        config: Full UHEConfig. Sweep parameters live in config.tori_sweep.
    """
    sweep_root      = Path(config.tori_sweep.output_root)
    sweep_root.mkdir(parents=True, exist_ok=True)
    atomic_write_json(sweep_root / "runner_mode.json", {
        "runner_version": _RUNNER_VERSION,
        "mode": "tori_count_meta_selected",
        "fixed_walk_enabled": False,
    }, indent=2)
    total_epochs    = config.tori_sweep.total_epochs
    num_tori_values = _existing_tori_values(sweep_root)
    run_dirs = {n: sweep_root / f"tori_{n:04d}" for n in num_tori_values}
    completed_steps = _read_controller_step(sweep_root)

    print(
        f"\n[sweep-tori] Meta-guided TORI-count training"
        f"  existing={num_tori_values or 'none'}",
        flush=True,
    )
    print("[sweep-tori] fixed TORI-count walking is OFF; count is selected by meta-network", flush=True)
    print(f"[sweep-tori] Output root: {sweep_root}", flush=True)
    print(
        f"[sweep-tori] Controller steps: {completed_steps + 1} -> {total_epochs}"
        f"  ({max(0, total_epochs - completed_steps)} to go)\n",
        flush=True,
    )

    if completed_steps >= total_epochs:
        print("[sweep-tori] Controller target already reached -- nothing to do.", flush=True)
        _write_summary(sweep_root, num_tori_values, run_dirs)
        return

    # latest EpochResult per num_tori -- updated each round for the live table.
    latest: dict[int, EpochResult] = {}

    for step in range(completed_steps + 1, total_epochs + 1):
        print(f"\n{'='*60}", flush=True)
        print(f"[sweep-tori] Controller step {step}/{total_epochs}", flush=True)
        print(f"{'='*60}", flush=True)

        pre_result = train_tori_count_live(config, sweep_root)
        num_tori = _selected_tori_count(config, pre_result, sweep_root)
        if num_tori not in run_dirs:
            _add_tori_count(config, num_tori, num_tori_values, run_dirs, sweep_root, pre_result)
        rd = run_dirs[num_tori]
        target_epoch = _read_epoch(rd) + 1

        _write_controller_decision(sweep_root, step, num_tori, target_epoch, pre_result)
        print(
            f"[tori-count] selected num_tori={num_tori} target_epoch={target_epoch}",
            flush=True,
        )
        print(f"[sweep-tori] run_dir={rd}", flush=True)

        result = alternate_train_one_epoch(config, num_tori, rd, target_epoch)
        latest[num_tori] = result
        train_overseer_live(config, sweep_root)
        post_result = train_tori_count_live(config, sweep_root)
        post_count = _recommended_tori_count(config, post_result)
        if post_count is not None and post_count not in run_dirs:
            _add_tori_count(config, post_count, num_tori_values, run_dirs, sweep_root, post_result)

        atomic_write_json(sweep_root / "controller_step.json", step)
        _print_round_table(latest, num_tori_values, step)
        _write_summary(sweep_root, num_tori_values, run_dirs)

    print(f"\n[sweep-tori] Sweep complete.  Summary -> {sweep_root / 'sweep_summary.json'}", flush=True)
    _print_final_table(latest, num_tori_values)


# ── Display helpers ───────────────────────────────────────────────────────────

def _print_round_table(
    latest: dict[int, EpochResult],
    num_tori_values: list[int],
    epoch: int,
) -> None:
    """Print a live comparison table after each round."""
    print(
        f"\n{'num_tori':>10}  {'HoloVal%':>9}  {'ToriVal%':>9}"
        f"  {'Advantage':>10}  {'BestHolo%':>10}  {'BestTori%':>10}",
        flush=True,
    )
    print("-" * 68, flush=True)
    for n in num_tori_values:
        if n not in latest:
            continue
        r = latest[n]
        adv = (r.tori_val_content_pct - r.holo_val_content_pct) * 100
        skip = " (skip)" if r.skipped else ""
        print(
            f"{n:>10}  "
            f"{r.holo_val_content_pct*100:>8.1f}%  "
            f"{r.tori_val_content_pct*100:>8.1f}%  "
            f"{adv:>+9.1f}pp  "
            f"{r.best_holo_val*100:>9.1f}%  "
            f"{r.best_tori_val*100:>9.1f}%"
            f"{skip}",
            flush=True,
        )


def _print_final_table(
    latest: dict[int, EpochResult],
    num_tori_values: list[int],
) -> None:
    """Print the final ranked table sorted by best tori val."""
    ranked = sorted(
        [latest[n] for n in num_tori_values if n in latest],
        key=lambda r: r.best_tori_val,
        reverse=True,
    )
    print(
        f"\n{'='*60}\n"
        f"TORI SWEEP RESULTS -- ranked by best tori val content%\n"
        f"{'='*60}",
        flush=True,
    )
    print(
        f"{'Rank':>4}  {'num_tori':>10}  {'BestTori%':>10}"
        f"  {'BestHolo%':>10}  {'Advantage':>10}  {'BestEp':>7}",
        flush=True,
    )
    print("-" * 60, flush=True)
    for rank, r in enumerate(ranked, start=1):
        adv = (r.best_tori_val - r.best_holo_val) * 100
        print(
            f"{rank:>4}  {r.num_tori:>10}  "
            f"{r.best_tori_val*100:>9.1f}%  "
            f"{r.best_holo_val*100:>9.1f}%  "
            f"{adv:>+9.1f}pp  "
            f"{r.best_tori_ep:>7}",
            flush=True,
        )
    if ranked:
        best = ranked[0]
        print(
            f"\n-> Best config: num_tori={best.num_tori}"
            f"  val={best.best_tori_val*100:.1f}%",
            flush=True,
        )


def _write_summary(
    sweep_root: Path,
    num_tori_values: list[int],
    run_dirs: dict[int, Path],
) -> None:
    """Write sweep_summary.json from each config's comparison.jsonl."""
    summary: list[dict[str, Any]] = []
    for n in num_tori_values:
        rd = run_dirs[n]
        comp_path = rd / "comparison.jsonl"
        if not comp_path.exists():
            continue
        try:
            lines = comp_path.read_text().strip().splitlines()
            records = [json.loads(l) for l in lines if l.strip()]
            if not records:
                continue
            best_tori = max(records, key=lambda r: r.get("tori_val_content_pct", 0))
            best_holo = max(records, key=lambda r: r.get("holo_val_content_pct", 0))
            last      = records[-1]
            summary.append({
                "num_tori":                  n,
                "epochs_run":                last.get("epoch", 0),
                "best_tori_val_content_pct": best_tori.get("tori_val_content_pct", 0),
                "best_tori_epoch":           best_tori.get("epoch", 0),
                "best_holo_val_content_pct": best_holo.get("holo_val_content_pct", 0),
                "best_holo_epoch":           best_holo.get("epoch", 0),
                "run_dir":                   str(rd),
            })
        except Exception:
            continue
    atomic_write_json(sweep_root / "sweep_summary.json", summary, indent=2)


def _recommended_tori_count(
    config: UHEConfig,
    result: dict[str, Any] | None,
) -> int | None:
    if not result:
        return None
    count = int(result.get("predicted_count") or result.get("selected_result", {}).get("num_tori", 0))
    count = max(config.tori_count.min_count, min(config.tori_count.max_count, count))
    if count < 1:
        return None
    return count


def _selected_tori_count(
    config: UHEConfig,
    result: dict[str, Any] | None,
    sweep_root: Path,
) -> int:
    count = _recommended_tori_count(config, result)
    source = "live_tori_count_meta_network"
    if count is None:
        best = _read_best_tori_count_result(sweep_root)
        count = _recommended_tori_count(config, best)
        source = "saved_tori_count_meta_network"
    if count is None:
        count = int(getattr(config.tori_encoder, "num_tori", config.tori_count.min_count))
        source = "bootstrap_no_meta_records"
    count = max(config.tori_count.min_count, min(config.tori_count.max_count, int(count)))
    with (sweep_root / "tori_count_selection.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "source": source,
            "selected_num_tori": count,
            "meta_result": result,
        }) + "\n")
    return count


def _read_best_tori_count_result(sweep_root: Path) -> dict[str, Any] | None:
    path = sweep_root / "tori_count" / "tori_count_best_result.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _write_controller_decision(
    sweep_root: Path,
    step: int,
    num_tori: int,
    target_epoch: int,
    result: dict[str, Any] | None,
) -> None:
    with (sweep_root / "controller_decisions.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "step": step,
            "num_tori": num_tori,
            "target_epoch": target_epoch,
            "source": "tori_count_meta_network" if result else "saved_or_bootstrap_tori_count",
            "result": result,
        }) + "\n")


def _add_tori_count(
    config: UHEConfig,
    count: int,
    num_tori_values: list[int],
    run_dirs: dict[int, Path],
    sweep_root: Path,
    result: dict[str, Any] | None,
) -> None:
    if count < 1 or count in run_dirs:
        return
    num_tori_values.append(count)
    num_tori_values.sort()
    run_dirs[count] = sweep_root / f"tori_{count:04d}"
    with (sweep_root / "tori_count_active_changes.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "action": "add_tori_count",
            "num_tori": count,
            "source": "tori_count_meta_network",
            "result": result,
        }) + "\n")
    print(f"[tori-count] active change: added num_tori={count} to the sweep", flush=True)
