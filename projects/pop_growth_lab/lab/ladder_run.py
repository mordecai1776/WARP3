# WARP3/projects/pop_growth_lab/lab/ladder_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ladder_run.py
#  Used by   : by hand: python -m pop_growth_lab.lab.ladder_run <seconds> <seeds>; tests.
#  Uses      : lab/tasks.py (LADDER), lab/stuck.py (Stuck - a network held at one node), lab/measure.py (unseen),
#              lab/long_run.py (long), lab/rules (every_rule); stdlib json, sys, time, pathlib.
#  Description:
#    WHERE ONE NODE STOPS BEING ENOUGH, AND THE SHORTEST WAY ON FROM THERE. The tasks are a ladder, each asking a
#    little more than the one before. On every rung:
#      1. a real pop network held at its one node is taught until it stops getting better - what a single node
#         can do there (its share right on rows never shown);
#      2. from that very network every rule is run for the same teaching - what it reaches and with how many nodes.
#    The first rung where one node falls short of what a grown network reaches is where more than one node is
#    needed. On each rung past it, the best rule is the one that gets the most right with the fewest nodes; the
#    fewest nodes any rule needed to do as well as the best is the least found so far for that rung.
#    Written to results/ladder.jsonl; said as it goes; two tables at the end.
#  User intention (Andrew, 2026-11-27 14:21): "bigger models can do better than a single node and the better they
#    are designed for the task the better they do. What we need to do is find the best path that we can get go
#    from one node to the least amount needed ... look how complex a thing needs to be to require more than a
#    single node and start from there."
# ============================================================================
"""Find the rung where one node is not enough, then the rule that gets furthest from one node with the fewest."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from .long_run import TURNS, long
from .measure import unseen
from .rules import every_rule
from .stuck import Stuck
from .tasks import LADDER

RESULTS = Path(__file__).resolve().parents[1] / "results" / "ladder.jsonl"


def tables(rows: list) -> str:
    """Intention (Andrew 2026-11-27 17:31: not a close score - more right with less): for each rung what one node
    gets, then the rules that are AHEAD on it - nothing is more right for the weights it ends with and the work
    it took (lab/cost.py; no allowance) - cheapest first; then each rule over all rungs with its weights, its
    work, and on how many runs it was still getting more right at its last turn."""
    from .cost import Cost, frontier
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    lines, by_task = [], {}
    for row in rows:
        by_task.setdefault(row["task"], []).append(row)
    for task, got in by_task.items():
        one = mean([r["one_node_right"] for r in got if "one_node_right" in r])
        lines.append(f"{task}: one node gets {one:.3f}")
        ran = {}
        for r in got:
            if "after" in r:
                ran.setdefault(r["rule"], []).append(r)
        costs = [Cost(rule, mean([r["after"]["right"] for r in g]), mean([r.get("weights", r["nodes_after"]) for r in g]),
                      mean([r.get("spent", r["batches"] * r["nodes_after"]) for r in g])) for rule, g in ran.items()]
        for cost in frontier(costs):
            lines.append(f"    ahead: {cost.name:40} right {cost.right:.3f} ({cost.right - one:+.3f} on one node)  "
                         f"weights {cost.weights:8.1f}  work {cost.spent:12.0f}")
    lines.append("")
    lines.append(f"{'rule':40} {'runs':>4} {'right':>6} {'nodes':>6} {'weights':>8} {'work':>12} {'still rising':>13}")
    by_rule = {}
    for row in rows:
        if "after" in row:
            by_rule.setdefault(row["rule"], []).append(row)
    for rule, g in sorted(by_rule.items(), key=lambda kv: -mean([r["after"]["right"] for r in kv[1]])):
        lines.append(f"{rule:40} {len(g):>4} {mean([r['after']['right'] for r in g]):>6.3f} {mean([r['nodes_after'] for r in g]):>6.1f} "
                     f"{mean([r.get('weights', float('nan')) for r in g]):>8.1f} {mean([r.get('spent', float('nan')) for r in g]):>12.0f} "
                     f"{sum(1 for r in g if r.get('last_gain', 0.0) > 0):>6} of {len(g):<3}")
    return "\n".join(lines)


def too_close(rows: list, task: str) -> list:
    """Intention: the two best rules on this rung when they cannot be told apart - their means closer than either
    differs between its own seeds; [] when they can (or fewer than two rules ran)."""
    mean = lambda values: sum(values) / len(values)
    ran = {}
    for row in rows:
        if row.get("task") == task and "after" in row:
            ran.setdefault(row["rule"], []).append(row["after"]["right"])
    top = sorted(ran, key=lambda rule: -mean(ran[rule]))[:2]
    if len(top) < 2:
        return []
    gap = mean(ran[top[0]]) - mean(ran[top[1]])
    return top if gap <= max(max(ran[rule]) - min(ran[rule]) for rule in top) else []


def main(seconds: float, seeds: int, say=print, ladder=LADDER, more_seconds: float = 0.0) -> list:
    """Intention: every rung and seed - one node first, then every rule from it; the time shared evenly. Then,
    for `more_seconds`, another seed at a time on the rungs whose two best rules are too close to call - those
    two rules only - until they come apart or the time is up."""
    rules, rows = every_rule(), []
    share = seconds / (len(ladder) * seeds) / (len(rules) + 1)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    began_all = None
    with RESULTS.open("a", encoding="utf-8") as out:
        plan = [(task, seed, rules) for task in ladder for seed in range(1, seeds + 1)]
        seed = seeds
        while plan:
            for task, seed, rules_now in plan:
                began = time.monotonic()
                stuck = Stuck(task, seed, share, one_node=True)
                spent = max(time.monotonic() - began, 1e-9)
                one = unseen(stuck.again(), task, seed)
                stretch = max(1, int(stuck.batches * share / spent / TURNS))
                first = {"task": task.name, "seed": seed, "one_node_right": one["right"], "one_node_loss": one["loss"],
                         "batches": stuck.batches, "stuck": stuck.reached, "when": time.strftime("%Y-%m-%d %H:%M:%S")}
                rows.append(first)
                out.write(json.dumps(first) + "\n")
                say(f"{time.strftime('%H:%M:%S')} {task.name} seed {seed}: ONE NODE gets {one['right']:.3f} right (loss {one['loss']:.4f}) "
                    f"after {stuck.batches} batches{'' if stuck.reached else ' (time up)'}; each rule is taught {stretch * TURNS} more")
                for name, made in rules_now.items():
                    try:
                        row = long(stuck, made(), stretch)
                    except Exception as exc:  # fault: ok one rule failing on one rung is written down and the run goes on
                        row = {"task": task.name, "rule": name, "why": f"{type(exc).__name__}: {exc}"}
                    row.update(seed=seed, when=time.strftime("%Y-%m-%d %H:%M:%S"))
                    rows.append(row)
                    out.write(json.dumps(row) + "\n")
                    out.flush()
                    if "after" in row:
                        say(f"{time.strftime('%H:%M:%S')}   {name:26} right {row['after']['right']:.3f} (loss {row['after']['loss']:.4f}), "
                            f"nodes {row['nodes_before']} -> {row['nodes_after']} (grew {row['grew']}, removed {row['removed']})")
                    else:
                        say(f"{time.strftime('%H:%M:%S')}   {name:26} failed: {row['why']}")
            # more seeds only where it is too close to call, while the time for that lasts
            began_all = began_all or time.monotonic()
            plan = []
            if time.monotonic() - began_all < more_seconds:
                seed += 1
                for task in ladder:
                    close = too_close(rows, task.name)
                    if close:
                        say(f"{time.strftime('%H:%M:%S')} {task.name}: {close[0]} and {close[1]} are too close to call - seed {seed}")
                        plan.append((task, seed, {name: rules[name] for name in close}))
    say(tables(rows))
    return rows


if __name__ == "__main__":
    # a fourth word "concepts" gives the ladder as concepts: one network a rung, the Eye's concept pair, taught
    # from text, pictures, sound and 3-D together down the Eye's own road (lab/modalities.py)
    from .modalities import ladder_as_concepts
    main(float(sys.argv[1]), int(sys.argv[2]), more_seconds=float(sys.argv[3]) if len(sys.argv) > 3 else 0.0,
         ladder=ladder_as_concepts() if len(sys.argv) > 4 and sys.argv[4] == "concepts" else LADDER)
