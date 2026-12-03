# WARP3/projects/pop_growth_lab/lab/settings_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/settings_run.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.settings_run <seconds> <seeds> [task]).
#  Uses      : lab/settings.py (all_settings, variants, born_config), lab/shapes.py (build), lab/study.py (watched,
#              jumpiness, steps_of, biggest_steps), lab/path_run.py (task_named); stdlib json, sys, time, pathlib.
#  Description:
#    EVERY SETTING, ONE AT A TIME. One task is taught from one node with the network left to its own growth,
#    removals and turns - the kind in which every setting can act - and watched all the way (lab/study.py):
#    first as it is born (the usual run, once a seed, so how far two usual runs differ is known), then again for
#    every variant of lab/settings.py - each setting changed alone, each way it can be. Every run keeps every
#    setting as it stood at the start and at the end, so a setting the network changed by itself shows.
#    Written to results/settings.jsonl and said as it goes. At the end results/SETTINGS.md: every variant set
#    beside the usual run of its seed - what it did to how right, to the bits, to the bits for each weight, to
#    the nodes and to how jumpy the learning was - ranked by how many times the usual runs' own difference in
#    bits it moved them; then what could not be run and why, and what was not varied and why.
#  User intention (Andrew, 2026-11-27 18:53): "lets get them all in there then ... as long as we cover all the
#    variables".
# ============================================================================
"""Each setting of the network changed alone, taught and watched, and set beside the usual run."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from .path_run import task_named
from .settings import all_settings, born_config, variants
from .shapes import build
from .study import biggest_steps, jumpiness, steps_of, watched

RESULTS = Path(__file__).resolve().parents[1] / "results" / "settings.jsonl"
READINGS = 32   # fault: ok how many readings a run is cut into - a measure's own grid; the stretch between comes from the time given


def one_run(task, seed: int, config, seconds: float) -> dict:
    """Intention: one network born from this config, one node, left to its own growth and turns, watched for the
    time given; every setting at the start and at the end."""
    net, number = build(task, seed, (1,), config=config)
    net.growth_held = False
    del net._offer_removals
    start = all_settings(net.config)
    # each stretch is ended by its time alone (lab/study.py watched): the run takes the time it was given
    readings = watched(net, task, seed, number, READINGS, None, slice_seconds=seconds / READINGS)
    return {"task": task.name, "seed": seed, "stretch": None, "readings": readings,
            "settings_start": start, "settings_end": all_settings(net.config)}


def measure(row: dict) -> dict:
    """Intention: a run in the few numbers the table sets side by side."""
    readings = row["readings"]
    last = readings[-1]
    return {"right": last["right"], "bits": last["bits"], "bits_per_weight": last["bits_per_weight"], "nodes": last["nodes"],
            "connections": last["connections"], "jumpiness": jumpiness(steps_of(readings, "bits")),
            "rows_at_biggest_step": next(r["rows_seen"] for r in readings if r["batches"] == biggest_steps(readings, "bits", 1)[0]["at_batches"])}


def table(rows: list, left: list) -> str:
    """Intention: every variant beside the usual run of its seed, the ones that moved the bits most first."""
    usual = {row["seed"]: measure(row) for row in rows if row.get("setting") == "usual" and "readings" in row}
    bits = [m["bits"] for m in usual.values()]
    differ = max(bits) - min(bits) if len(bits) > 1 else 0.0
    lines = ["# Every setting changed alone", "",
             f"Usual runs: {len(usual)}; they differ from each other by {differ:.4f} bits. 'times usual' is a variant's change in bits against that.", "",
             "| setting changed | runs | right | bits | bits per weight | nodes | connections | jumpiness | times usual |", "|---|---|---|---|---|---|---|---|---|"]
    groups, failed, self_changed = {}, [], set()
    for row in rows:
        if row.get("setting") == "usual":
            continue
        if "readings" not in row:
            failed.append(f"{row['setting']}: {row.get('why')}")
            continue
        if row["seed"] in usual:
            mine, base = measure(row), usual[row["seed"]]
            groups.setdefault(row["setting"], []).append({key: mine[key] - base[key] for key in base})
    for row in rows:
        if "settings_start" in row:
            self_changed.update(name for name, value in row["settings_start"].items() if row["settings_end"].get(name) != value)
    mean = lambda values: sum(values) / len(values)
    ranked = sorted(groups.items(), key=lambda kv: -abs(mean([d["bits"] for d in kv[1]])))
    for setting, changes in ranked:
        d = {key: mean([c[key] for c in changes]) for key in changes[0]}
        lines.append(f"| {setting} | {len(changes)} | {d['right']:+.3f} | {d['bits']:+.4f} | {d['bits_per_weight']:+.6f} | {d['nodes']:+.1f} | "
                     f"{d['connections']:+.1f} | {d['jumpiness']:+.3f} | {(abs(d['bits']) / differ if differ > 0 else float('nan')):.1f} |")
    lines += ["", "## Settings the network changed by itself during a run", *(sorted(self_changed) or ["none"]),
              "", "## Could not be run", *(failed or ["none"]), "", "## Not varied", *(left or ["none"])]
    return "\n".join(lines)


def main(seconds: float, seeds: int, task_name: str = "3_band", say=print, only=None) -> list:
    """Intention: the usual run and every variant, for every seed, the time shared evenly; each said and written;
    the table at the end. `only` keeps the variants whose name holds one of these words (a test's short run)."""
    task = task_named(task_name)
    config = born_config(task)
    made, left = variants(config)
    if only is not None:
        made = [(name, cfg) for name, cfg in made if any(word in name for word in only)]
    plan = [("usual", config)] + made
    share, rows = seconds / (len(plan) * seeds), []
    say(f"{time.strftime('%H:%M:%S')} {task.name}: {len(all_settings(config))} settings; {len(made)} variants, {len(left)} not varied; "
        f"{len(plan) * seeds} runs of {share:.0f} s")
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        for seed in range(1, seeds + 1):
            for name, cfg in plan:
                try:
                    row = one_run(task, seed, cfg, share)
                except Exception as exc:  # fault: ok a value the network cannot be born or taught with is written down as that
                    row = {"task": task.name, "seed": seed, "why": f"{type(exc).__name__}: {exc}"}
                row.update(setting=name, when=time.strftime("%Y-%m-%d %H:%M:%S"))
                rows.append(row)
                out.write(json.dumps(row) + "\n")
                out.flush()
                if "readings" in row:
                    m = measure(row)
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} {name}: right {m['right']:.3f}, bits {m['bits']:.3f}, nodes {m['nodes']}, "
                        f"connections {m['connections']}, jumpiness {m['jumpiness']:.3f}")
                else:
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} {name}: could not be run - {row['why']}")
    said = table(rows, left)
    (RESULTS.parent / "SETTINGS.md").write_text(said + "\n", encoding="utf-8")
    say(said)
    return rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "3_band")
