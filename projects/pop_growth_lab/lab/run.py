# WARP3/projects/pop_growth_lab/lab/run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/run.py
#  Used by   : by hand: python -m pop_growth_lab.lab.run [seconds] [seeds]; tests.
#  Uses      : lab/tasks.py, lab/stuck.py, lab/grow.py, lab/measure.py, lab/ways (every_way); stdlib json, sys, time, pathlib.
#  Description:
#    EVERY WAY ON EVERY TASK, FROM THE SAME STUCK NETWORK. For each task and seed a real network is taught until
#    stuck; each way grows one node on a copy of it and the copy is taught on; one line is written for each
#    (results/results.jsonl) and said as it goes. At the end a table: for each way, over every task and seed,
#    how much the loss on unseen batches changed at birth, how much lower it was after the same teaching, and
#    what share of the answer the node carries. The time given is shared out evenly: a part for each stuck
#    network, the rest for the ways.
#  User intention (Andrew, 2026-11-27 00:50): "a project where we can test as many ideas as we can and then once
#    it is done we can have it change all of the eye networks to that form."
# ============================================================================
"""Run every idea from the same stuck network and write down what each did."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from .grow import grow
from .measure import carried, taught, unseen
from .stuck import Stuck
from .tasks import TASKS
from .ways import every_way

RESULTS = Path(__file__).resolve().parents[1] / "results" / "results.jsonl"
STRETCHES = 4  # fault: ok how many times a way is measured as it learns; a measure's detail, nothing is decided by it


def one(stuck: Stuck, way, stretch: int) -> dict:
    """Intention: one way on one stuck network - grown, measured at birth, taught on, measured again."""
    net = stuck.again()
    before = unseen(net, stuck.task, stuck.seed)
    # a way that adds nothing is the line every other is read against: the same teaching, no new node
    said = grow(net, way) if getattr(way, "adds", True) else {"grown": True, "level": 0, "index": 0, "node": "none", "action": "nothing"}
    row = {"task": stuck.task.name, "seed": stuck.seed, "way": way.name, "stuck_after": stuck.batches,
           "stuck": stuck.reached, "nodes_before": stuck.nodes, "grows_first": True, "before": before, **said}
    if not said["grown"]:
        return row
    row["at_birth"] = unseen(net, stuck.task, stuck.seed)
    during = getattr(way, "during", None)
    hook = (lambda step, steps: during(net.model, said["level"], said["index"], step, steps)) if during else None
    row["after"] = taught(net, stuck.task, stuck.seed, stuck.batches, STRETCHES, stretch, hook)
    # how soon the node paid for itself: the first measure at which the unseen loss is under what it was before
    paid = [at for at, seen in enumerate(row["after"], 1) if seen["loss"] < before["loss"]]
    row["paid_at"] = paid[0] if paid else None
    row["loss_a_node"] = row["after"][-1]["loss"] * net.nodes()
    # whether the node is still there at the end: the network's own removal runs all through the teaching
    row["still_there"] = bool(getattr(way, "adds", True)) and bool(net.model.active_mask[said["level"], said["index"]] > 0.5)
    row["carried"] = round(carried(net, stuck.task, stuck.seed, said["level"], said["index"]), 4)
    row["nodes_after"] = net.nodes()
    return row


def table(rows: list) -> str:
    """Intention: each way's mean over every task and seed - the change at birth, the loss cut by the end, the
    share right at the end, what the node carries - best loss cut first."""
    by_way = {}
    for row in rows:
        if row.get("grown"):
            by_way.setdefault(row["way"], []).append(row)
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    # the loss columns are the middle value over the runs, not the mean: seen 2026-11-27, one pair whose loss ran
    # into the thousands made a way's mean loss cut -1722 while most of its runs were ordinary
    middle = lambda values: sorted(values)[len(values) // 2] if values else float("nan")
    lines = [f"{'way':28} {'runs':>4} {'birth change':>13} {'loss cut':>9} {'right':>6} {'carried':>8} {'paid':>5} {'never':>5} {'kept':>5}"]
    scored = []
    for way, got in by_way.items():
        scored.append((middle([r["before"]["loss"] - r["after"][-1]["loss"] for r in got]), way, got))
    for cut, way, got in sorted(scored, reverse=True):
        lines.append(f"{way:28} {len(got):>4} {middle([r['at_birth']['loss'] - r['before']['loss'] for r in got]):>+13.4f} "
                     f"{cut:>9.4f} {mean([r['after'][-1]['right'] for r in got]):>6.3f} {mean([r['carried'] for r in got]):>8.3f} "
                     f"{mean([r['paid_at'] for r in got if r.get('paid_at')]):>5.1f} {sum(1 for r in got if not r.get('paid_at')):>5} {mean([1.0 if r.get('still_there') else 0.0 for r in got]):>5.2f}")
    return "\n".join(lines)


def main(seconds: float, seeds: int, say=print) -> list:
    """Intention: every task and seed, every way; each line said and written as it is done; the table at the end."""
    ways = every_way()
    runs = len(TASKS) * seeds
    share = seconds / max(runs, 1) / (len(ways) + 1)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with RESULTS.open("a", encoding="utf-8") as out:
        for task in TASKS:
            for seed in range(1, seeds + 1):
                began = time.monotonic()
                stuck = Stuck(task, seed, share)
                spent = time.monotonic() - began
                stretch = max(1, int(stuck.batches * share / max(spent, 1e-9) / STRETCHES))
                say(f"{time.strftime('%H:%M:%S')} {task.name} seed {seed}: {'stuck' if stuck.reached else 'time up'} after "
                    f"{stuck.batches} batches, loss {stuck.loss:.4f}, {stuck.nodes} nodes; each way is taught {stretch * STRETCHES} more")
                for way in ways.values():
                    row = one(stuck, way, stretch)
                    row["when"] = time.strftime("%Y-%m-%d %H:%M:%S")
                    rows.append(row)
                    out.write(json.dumps(row) + "\n")
                    out.flush()
                    if row.get("grown"):
                        say(f"{time.strftime('%H:%M:%S')}   {way.name:26} {row['node']} ({row['action']}): unseen loss "
                            f"{row['before']['loss']:.4f} -> birth {row['at_birth']['loss']:.4f} -> {row['after'][-1]['loss']:.4f}, "
                            f"right {row['after'][-1]['right']:.3f}, carries {row['carried']:.3f}")
                    else:
                        say(f"{time.strftime('%H:%M:%S')}   {way.name:26} not grown: {row.get('why')}")
    say(table(rows))
    return rows


def real(seconds: float, most: int, state, say=print, repeats: int = 1) -> list:
    """Intention (Andrew 2026-11-27 13:11: "all of it"): every way on the Eye's own kept pairs - the ones with the
    most nodes - each from the very same saved network, taught its own held-back rows and measured on the rows
    held out. The time is shared evenly over the pairs and the ways."""
    from .real import RealStuck, biggest_pairs
    eye_home = Path(state) / "models" / "eye"
    ways, rows = every_way(), []
    picked = biggest_pairs(eye_home, most)
    # each pair is run \`repeats\` times, its taught rows starting at another place each time (more seeds a pair)
    picked = [(stem, nodes, turn) for stem, nodes in picked for turn in range(repeats)]
    share = seconds / max(len(picked), 1) / len(ways)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        for seed, (stem, nodes, _turn) in enumerate(picked, 1):
            stuck = RealStuck(eye_home, stem, seed)
            if not stuck.usable:
                say(f"{time.strftime('%H:%M:%S')} pair {stem} ({nodes} nodes): not usable (not read, or too few held rows)")
                continue
            began = time.monotonic()
            trial = stuck.again()
            taught(trial, stuck.task, seed, 0, 1, 1)
            stretch = max(1, int(share / max(time.monotonic() - began, 1e-9) / STRETCHES))
            say(f"{time.strftime('%H:%M:%S')} {stuck.task.name}: {stuck.nodes} nodes, {len(stuck.task.teach)} rows taught, "
                f"{len(stuck.task.unseen)} held out; each way is taught {stretch * STRETCHES} batches")
            for way in ways.values():
                try:
                    row = one(stuck, way, stretch)
                except Exception as exc:  # fault: ok one way failing on one pair is written down and the run goes on
                    row = {"task": stuck.task.name, "seed": seed, "way": way.name, "grown": False, "why": f"{type(exc).__name__}: {exc}"}
                row.update(when=time.strftime("%Y-%m-%d %H:%M:%S"), real=True)
                rows.append(row)
                out.write(json.dumps(row) + "\n")
                out.flush()
                if row.get("grown"):
                    say(f"{time.strftime('%H:%M:%S')}   {way.name:26} {row['node']} ({row['action']}): unseen loss "
                        f"{row['before']['loss']:.4f} -> birth {row['at_birth']['loss']:.4f} -> {row['after'][-1]['loss']:.4f}, "
                        f"right {row['after'][-1]['right']:.3f}, carries {row['carried']:.3f}, paid at {row['paid_at']}")
                else:
                    say(f"{time.strftime('%H:%M:%S')}   {way.name:26} not grown: {row.get('why')}")
    say(table(rows))
    return rows


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "real":
        real(float(sys.argv[2]), int(sys.argv[3]), sys.argv[4], repeats=int(sys.argv[5]) if len(sys.argv) > 5 else 1)
        raise SystemExit(0)
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 600.0, int(sys.argv[2]) if len(sys.argv) > 2 else 2)  # fault: ok a hand run's own length when none is given
