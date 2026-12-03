# WARP3/projects/pop_growth_lab/lab/dial_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/dial_run.py
#  Used by   : by hand: python -m pop_growth_lab.lab.dial_run <seconds> <seeds>; tests.
#  Uses      : lab/dials.py (DIALS, at), lab/shapes.py (SHAPES, made); stdlib json, sys, time, pathlib.
#  Description:
#    WHERE ONE NODE STOPS BEING ENOUGH, AND THE LEAST THAT IS. For each dial, at each turn from a single line to
#    the harder thing, every shape is made and taught whole, each seed. Then, for each turn: what one node gets
#    right, what the best shape gets, and the least shape that does as well as the best (within the spread the
#    seeds show). The first turn at which one node is no longer among those is where more than one node is first
#    needed, and the least shape there is the target every path from one node is judged against.
#    Written to results/dials.jsonl; said as it goes; a table for each dial.
#  User intention (Andrew, 2026-11-27 14:21 and 14:42).
# ============================================================================
"""Turn each dial, make every shape at each turn, and say where one node falls short and what the least is."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from .dials import DIALS, at
from .shapes import SHAPES, made

RESULTS = Path(__file__).resolve().parents[1] / "results" / "dials.jsonl"
TURNS = (0.0, 0.25, 0.5, 0.75, 1.0)  # fault: ok the places the dial is read at; a measure's own grid, nothing in a network is set by it


def table(rows: list) -> str:
    """Intention (Andrew 2026-11-27 17:31: more right with less): for each dial and turn - what one node gets, and
    the shapes that are AHEAD (nothing is more right for its weights and work; no allowance), cheapest first, each
    with what it gains on one node; and the first turn at which some shape is more right than one node."""
    from .cost import Cost, frontier
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    lines, cells = [], {}
    for row in rows:
        dial, turn = row["task"].split("@")
        cells.setdefault(dial, {}).setdefault(float(turn), {}).setdefault(tuple(row["asked"]), []).append(row)
    for dial, turns in cells.items():
        lines.append(f"{dial}")
        first = None
        for turn in sorted(turns):
            costs = [Cost(shape, mean([r["right"] for r in got]), mean([r.get("weights", r["nodes"]) for r in got]),
                          mean([r.get("spent", r["nodes"] * r["batches"]) for r in got])) for shape, got in turns[turn].items()]
            one = next((cost.right for cost in costs if cost.name == (1,)), float("nan"))
            lines.append(f"  turn {turn:.2f}: one node gets {one:.3f}")
            for cost in frontier(costs):
                lines.append(f"      ahead: {str(cost.name):10} right {cost.right:.3f} ({cost.right - one:+.3f} on one node)  "
                             f"weights {cost.weights:8.1f}  work {cost.spent:12.0f}")
            if first is None and any(cost.right > one for cost in costs):
                first = turn
        lines.append(f"  more than one node is first needed at turn: {first}")
    return "\n".join(lines)


def main(seconds: float, seeds: int, say=print, dials=tuple(DIALS), turns=TURNS, shapes=SHAPES) -> list:
    """Intention: every dial, turn, shape and seed, the time shared evenly; each line said and written."""
    share = seconds / (len(dials) * len(turns) * len(shapes) * seeds)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with RESULTS.open("a", encoding="utf-8") as out:
        for dial in dials:
            for turn in turns:
                task = at(dial, turn)
                for shape in shapes:
                    for seed in range(1, seeds + 1):
                        try:
                            row = made(task, seed, shape, share)
                        except Exception as exc:  # fault: ok one shape failing is written down and the run goes on
                            say(f"{time.strftime('%H:%M:%S')} {task.name} {shape} seed {seed}: failed - {type(exc).__name__}: {exc}")
                            continue
                        row["when"] = time.strftime("%Y-%m-%d %H:%M:%S")
                        rows.append(row)
                        out.write(json.dumps(row) + "\n")
                        out.flush()
                        say(f"{time.strftime('%H:%M:%S')} {task.name} asked {shape} got {tuple(row['shape'])} seed {seed}: "
                            f"right {row['right']:.3f} (loss {row['loss']:.4f}) after {row['batches']} batches")
    say(table(rows))
    return rows


if __name__ == "__main__":
    # a third word names the dials, commas between ("eye:1,eye:2" for the Eye's two biggest pairs)
    main(float(sys.argv[1]), int(sys.argv[2]), **({"dials": tuple(sys.argv[3].split(","))} if len(sys.argv) > 3 else {}))
