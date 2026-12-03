# WARP3/projects/pop_growth_lab/lab/long_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/long_run.py
#  Used by   : by hand: python -m pop_growth_lab.lab.long_run <seconds> <how many pairs> <state>; tests.
#  Uses      : lab/real.py (RealStuck, biggest_pairs), lab/measure.py (unseen), lab/stuck.py (ROWS, batch_seed),
#              lab/rules (every_rule); stdlib json, sys, time, pathlib.
#  Description:
#    EVERY RULE OVER A LONG STRETCH, FROM THE SAME KEPT PAIR. Each rule gets a copy of the same pair of the Eye,
#    is taught the same batches of the pair's own rows, and has its turn after every stretch. Written down for
#    each (results/rules.jsonl) and said as it goes: the loss and share right on the rows held out, before and
#    at the end; how many nodes it ended with, how many it grew and removed; and the loss times the nodes (a
#    smaller network that does as well is the better one). A table at the end, best loss on unseen rows first.
#  User intention (Andrew, 2026-11-27 13:11): "all of it"; 2026-10-01: "it should prefer when smaller models do better".
# ============================================================================
"""Run each rule for the same long teaching on the Eye's own pairs and write down what it came to."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from .measure import unseen
from .rules import every_rule
from .stuck import ROWS, batch_seed

RESULTS = Path(__file__).resolve().parents[1] / "results" / "rules.jsonl"
TURNS = 8  # fault: ok how many turns a rule has in a run; a measure's detail - the stretch between them comes from the time given


def long(stuck, rule, stretch: int, turns: int = TURNS) -> dict:
    """Intention: one rule on one kept pair - taught a stretch, the rule's turn, and again; what it came to."""
    net = stuck.again()
    rule.setup(net)
    from .cost import weights_in_use, work
    before, nodes_before, number = unseen(net, stuck.task, stuck.seed), net.nodes(), 0
    # Andrew 2026-11-27 17:31 (more right with less, and continuing): after every turn - how right on the rows
    # never shown, the weights in use, and the work so far (each stretch at the weights it was taught with)
    spent, curve = work(weights_in_use(net), getattr(stuck, "batches", 0)), []
    for _ in range(turns):
        weights = weights_in_use(net)
        for _ in range(stretch):
            inputs, spread = stuck.task.batch(ROWS, batch_seed(stuck.seed, number))
            net.learn(inputs.to(net.device), spread.to(net.device))
            number += 1
        spent += work(weights, stretch)
        rule.turn(net)
        seen = unseen(net, stuck.task, stuck.seed)
        curve.append({"batches": number, "right": seen["right"], "loss": seen["loss"], "nodes": net.nodes(),
                      "weights": weights_in_use(net), "spent": spent})
    after = unseen(net, stuck.task, stuck.seed)
    last_gain = curve[-1]["right"] - (curve[-2]["right"] if len(curve) > 1 else before["right"]) if curve else 0.0
    return {"task": stuck.task.name, "rule": rule.name, "before": before, "after": after, "nodes_before": nodes_before,
            "nodes_after": net.nodes(), "grew": rule.grew, "removed": rule.removed, "batches": number,
            "loss_times_nodes": after["loss"] * net.nodes(), "weights": weights_in_use(net), "spent": spent,
            "curve": curve, "last_gain": last_gain}


def table(rows: list) -> str:
    """Intention: each rule's mean over the pairs - loss on unseen rows at the end, share right, nodes at the end,
    grown, removed, loss times nodes - lowest unseen loss first."""
    by_rule = {}
    for row in rows:
        if "after" in row:
            by_rule.setdefault(row["rule"], []).append(row)
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    lines = [f"{'rule':28} {'runs':>4} {'unseen loss':>12} {'right':>6} {'nodes':>6} {'grew':>5} {'removed':>8} {'loss x nodes':>13}"]
    for rule, got in sorted(by_rule.items(), key=lambda kv: mean([r["after"]["loss"] for r in kv[1]])):
        lines.append(f"{rule:28} {len(got):>4} {mean([r['after']['loss'] for r in got]):>12.4f} {mean([r['after']['right'] for r in got]):>6.3f} "
                     f"{mean([r['nodes_after'] for r in got]):>6.1f} {mean([r['grew'] for r in got]):>5.1f} {mean([r['removed'] for r in got]):>8.1f} "
                     f"{mean([r['loss_times_nodes'] for r in got]):>13.3f}")
    return "\n".join(lines)


def main(seconds: float, most: int, state, say=print) -> list:
    """Intention: every rule on the Eye's biggest kept pairs; the time shared evenly; each line said and written."""
    from .real import RealStuck, biggest_pairs
    eye_home, rules, rows = Path(state) / "models" / "eye", every_rule(), []
    picked = biggest_pairs(eye_home, most)
    share = seconds / max(len(picked), 1) / len(rules)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        for seed, (stem, nodes) in enumerate(picked, 1):
            stuck = RealStuck(eye_home, stem, seed)
            if not stuck.usable:
                say(f"{time.strftime('%H:%M:%S')} pair {stem} ({nodes} nodes): not usable")
                continue
            began = time.monotonic()
            trial = stuck.again()
            inputs, spread = stuck.task.batch(ROWS, 0)
            trial.learn(inputs.to(trial.device), spread.to(trial.device))
            stretch = max(1, int(share / max(time.monotonic() - began, 1e-9) / TURNS))
            say(f"{time.strftime('%H:%M:%S')} {stuck.task.name}: {stuck.nodes} nodes; each rule is taught {stretch * TURNS} batches in {TURNS} turns")
            for name, made in rules.items():
                try:
                    row = long(stuck, made(), stretch)
                except Exception as exc:  # fault: ok one rule failing on one pair is written down and the run goes on
                    row = {"task": stuck.task.name, "rule": name, "why": f"{type(exc).__name__}: {exc}"}
                row["when"] = time.strftime("%Y-%m-%d %H:%M:%S")
                rows.append(row)
                out.write(json.dumps(row) + "\n")
                out.flush()
                if "after" in row:
                    say(f"{time.strftime('%H:%M:%S')}   {name:26} unseen loss {row['before']['loss']:.4f} -> {row['after']['loss']:.4f}, right "
                        f"{row['after']['right']:.3f}, nodes {row['nodes_before']} -> {row['nodes_after']} (grew {row['grew']}, removed {row['removed']})")
                else:
                    say(f"{time.strftime('%H:%M:%S')}   {name:26} failed: {row['why']}")
    say(table(rows))
    return rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
