# WARP3/projects/pop_growth_lab/lab/summary.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/summary.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.summary); tests.
#  Uses      : the lab's results files (results/ladder.jsonl, dials.jsonl, paths.jsonl) - read only;
#              lab/long_run.py (TURNS); stdlib.
#  Description:
#    ONE TABLE AT THE END. Every run writes its own lines; this reads them all and says, for each task: what one
#    node gets right, then every way (a rule, a made shape, a path) that is AHEAD - nothing is more right for the
#    weights it uses and the work it took, with no allowance for "close" (lab/cost.py) - cheapest first, with what
#    it gains on one node, how many runs and how far they differ, whether it was still getting more right when it
#    stopped, and whether a fresh network of a path's size did as well. Written to results/SUMMARY.md and said. A ladder run that taught one batch
#    a turn is a test's run and is left out.
#  User intention (Andrew, 2026-11-27 14:21): "find the best path that we can get go from one node to the least
#    amount needed"; 15:57: the plan, number 10.
# ============================================================================
"""For each task: one node, and every way that is more right for less."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .long_run import TURNS

RESULTS = Path(__file__).resolve().parents[1] / "results"


def lines_of(path: Path) -> list:
    """Intention: every whole line of a results file as data; none when the file is not there."""
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():  # fault: ok the lab's own append-only notes, read as written
        try:
            rows.append(json.loads(line))
        except ValueError:  # fault: ok a line cut short by a stopped run is passed over
            continue
    return rows


def mean(values: list) -> float:
    """Intention: the mean; not-a-number of nothing."""
    return sum(values) / len(values) if values else float("nan")


def gap(values: list) -> float:
    """Intention: how far the seeds differ - the most less the least."""
    return max(values) - min(values) if values else float("nan")


def from_ladder(rows: list, found: dict) -> None:
    """Intention: one node's share right, and each rule as a way with what it ended at: right, weights, work."""
    for row in rows:
        task = found.setdefault(row.get("task"), {"one": [], "ways": {}})
        if "one_node_right" in row:
            task["one"].append(row["one_node_right"])
        elif "after" in row and row.get("batches", 0) > TURNS:      # one batch a turn is a test's run
            task["ways"].setdefault(("rule", row["rule"]), []).append(
                (row["after"]["right"], row.get("weights", row["nodes_after"]), row.get("spent", row["nodes_after"] * row["batches"]),
                 row.get("last_gain", 0.0) > 0))


def from_dials(rows: list, found: dict) -> None:
    """Intention: each made shape as a way; the one-node shape is also what one node gets."""
    for row in rows:
        task = found.setdefault(row.get("task"), {"one": [], "ways": {}})
        shape = tuple(row.get("asked", ()))
        task["ways"].setdefault(("made shape", str(shape)), []).append(
            (row["right"], row.get("weights", row["nodes"]), row.get("spent", row["nodes"] * row.get("batches", 0)), False))
        if shape == (1,):
            task["one"].append(row["right"])


def from_paths(rows: list, found: dict) -> None:
    """Intention: each task's most right paths as ways, and what a fresh network of the path's size did."""
    for row in rows:
        task = found.setdefault(row.get("task"), {"one": [], "ways": {}})
        task["one"].append(row["one_node"]["right"])
        best = row["best_path"]
        moves = " > ".join(step["move"] for step in best["steps"]) or "(no move)"
        task["ways"].setdefault(("path", moves), []).append(
            (best["right"], best.get("weights", best["nodes"]), best.get("spent", best["nodes"] * best.get("taught", 0)),
             row.get("last_move_gain", 0.0) > 0))
        fresh = row.get("fresh_at_found_shape")
        if fresh:
            task.setdefault("fresh", []).append((fresh["right"], best["right"]))


def table(found: dict) -> str:
    """Intention (Andrew 2026-11-27 17:31: more right with less, and continuing): for each task what one node
    gets, then every way that is AHEAD - nothing is more right for the weights it uses and the work it took, no
    allowance - cheapest first, with what it gains on one node, how many runs it is the mean of, how far they
    differ, and whether it was still getting more right when it stopped."""
    from .cost import Cost, frontier
    lines = []
    for name in sorted(key for key in found if key):
        task, one = found[name], mean(found[name]["one"])
        lines.append(f"## {name}")
        lines.append(f"one node: {one:.3f}")
        costs = []
        for way, got in task["ways"].items():
            cost = Cost(way, mean([g[0] for g in got]), mean([g[1] for g in got]), mean([g[2] for g in got]))
            cost.runs, cost.differ, cost.rising = len(got), gap([g[0] for g in got]), sum(1 for g in got if g[3])
            costs.append(cost)
        if not costs:
            lines.append("no run yet")
        else:
            lines.append("| ahead by | right | on one node | weights | work | runs | they differ by | still rising |")
            lines.append("|---|---|---|---|---|---|---|---|")
        for cost in frontier(costs):
            lines.append(f"| {cost.name[0]}: {cost.name[1]} | {cost.right:.3f} | {cost.right - one:+.3f} | {cost.weights:.0f} | "
                         f"{cost.spent:.0f} | {cost.runs} | {cost.differ:.3f} | {cost.rising} of {cost.runs} |")
        fresh = task.get("fresh")
        if fresh:
            lines.append(f"a fresh network of the path's size: {mean([f for f, _p in fresh]):.3f} (the path: {mean([p for _f, p in fresh]):.3f})")
        lines.append("")
    return "\n".join(lines)


def main(results: Path = RESULTS, say=print) -> str:
    """Intention: read every results file, say the table and write it down."""
    found = {}
    from_ladder(lines_of(Path(results) / "ladder.jsonl"), found)
    from_dials(lines_of(Path(results) / "dials.jsonl"), found)
    from_paths(lines_of(Path(results) / "paths.jsonl"), found)
    said = table(found)
    (Path(results) / "SUMMARY.md").write_text("# Pop growth lab: from one node to the least needed\n\n" + said + "\n", encoding="utf-8")
    say(said)
    return said


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else RESULTS)
