# WARP3/projects/pop_growth_lab/lab/plug_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/plug_run.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.plug_run <seconds> <seeds>).
#  Uses      : lab/concept_world.py (WORLD, levels, concept, plugged, Learned), lab/shapes.py (build),
#              lab/measure.py (unseen), lab/cost.py (weights_in_use, work, Cost, beats), lab/stuck.py (ROWS,
#              batch_seed); stdlib json, sys, time, pathlib.
#  Description:
#    DOES A CONCEPT DO BETTER FOR LESS WHEN IT USES LOWER CONCEPTS? For each seed the world is taught from the
#    bottom up, every concept from one node with the network's own growth, for the same time:
#      alone   - the concept reads only the piece;
#      plugged - the concept also reads, as tags, the lower concepts it is truly made of (taught first, plugged
#                themselves where they have parts).
#    Each is measured on pieces never shown: how right, the weights it uses, the work it took. Said and written
#    (results/plug.jsonl). The table sets alone beside plugged for every concept that has parts, says which is
#    ahead (more right, no more weights, no more work - lab/cost.py), and gives the whole world's weights both
#    ways: every concept alone, against the plugged ones with each lower concept counted once.
#  User intention (Andrew, 2026-11-27 20:11): "The point is to have concepts use other concepts in order to work
#    to take load off of their concept pair."
# ============================================================================
"""Teach the world alone and with lower concepts plugged in; set the two side by side."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from .concept_world import WORLD, Learned, concept, levels, plugged
from .cost import Cost, beats, weights_in_use, work
from .measure import unseen
from .shapes import build
from .stuck import ROWS, batch_seed

RESULTS = Path(__file__).resolve().parents[1] / "results" / "plug.jsonl"


def taught(task, seed: int, seconds: float) -> tuple:
    """Intention: the task's network from one node, left to its own growth, removals and turns, taught until it
    rests (the time given is the cap); (the network, what it came to)."""
    net, number = build(task, seed, (1,))
    net.growth_held = False
    del net._offer_removals
    # Intention (lab/rest.py, 2026-11-28): taught until it rests; `seconds` is only the cap. A set time measured
    # how busy the machine was (settings that cannot matter "moved" the share right by 0.12 to 0.25).
    from .rest import teach_to_rest
    done = teach_to_rest(net, task, seed, number, seconds)
    seen = unseen(net, task, seed)
    return net, {"right": seen["right"], "loss": seen["loss"], "nodes": net.nodes(), "weights": weights_in_use(net),
                 "spent": done["work"], "batches": done["batches"], "ended": done["ended"]}


def table(rows: list) -> str:
    """Intention: for every concept with parts, alone beside plugged (the means over the seeds) and which is ahead;
    then the whole world's weights each way."""
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    by = {}
    for row in rows:
        by.setdefault((row["concept"], row["way"]), []).append(row)
    lines = ["| concept | made of | alone: right | weights | work | plugged: right | weights | work | ahead |", "|---|---|---|---|---|---|---|---|---|"]
    for name in levels():
        parts = WORLD[name][1]
        if not parts or (name, "plugged") not in by:
            continue
        a, p = by[(name, "alone")], by[(name, "plugged")]
        one = Cost("alone", mean([r["right"] for r in a]), mean([r["weights"] for r in a]), mean([r["spent"] for r in a]))
        two = Cost("plugged", mean([r["right"] for r in p]), mean([r["weights"] for r in p]), mean([r["spent"] for r in p]))
        ahead = "plugged" if beats(two, one) else "alone" if beats(one, two) else "neither"
        lines.append(f"| {name} | {' + '.join(parts)} | {one.right:.3f} | {one.weights:.0f} | {one.spent:.0f} | {two.right:.3f} | "
                     f"{two.weights:.0f} | {two.spent:.0f} | {ahead} |")
    alone = sum(mean([r["weights"] for r in by[(name, "alone")]]) for name in levels() if (name, "alone") in by)
    shared = sum(mean([r["weights"] for r in by[(name, "plugged" if WORLD[name][1] else "alone")]]) for name in levels()
                 if (name, "plugged" if WORLD[name][1] else "alone") in by)
    lines += ["", f"the whole world's weights: every concept alone {alone:.0f}; with lower concepts plugged in (each counted once) {shared:.0f}"]
    return "\n".join(lines)


def main(seconds: float, seeds: int, say=print, pool: int | None = None) -> list:
    """Intention: every seed, the world from the bottom up; each concept alone, and plugged where it has parts;
    the time shared evenly over the teachings."""
    order = levels()
    teachings = len(order) + sum(1 for name in order if WORLD[name][1])
    share, rows = seconds / (seeds * teachings), []
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        for seed in range(1, seeds + 1):
            learned = {}
            for name in order:
                parts = WORLD[name][1]
                ways = [("alone", concept(name, pool))]
                if parts:
                    ways.append(("plugged", plugged(name, [learned[part] for part in parts], pool)))
                for way, task in ways:
                    net, got = taught(task, seed, share)
                    row = {"concept": name, "way": way, "task": task.name, "seed": seed, "made_of": list(parts), **got,
                           "when": time.strftime("%Y-%m-%d %H:%M:%S")}
                    rows.append(row)
                    out.write(json.dumps(row) + "\n")
                    out.flush()
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} {name} {way}: right {got['right']:.3f}, nodes {got['nodes']}, "
                        f"weights {got['weights']}, work {got['spent']}, batches {got['batches']}")
                    if way == ("plugged" if parts else "alone"):
                        learned[name] = Learned(name, task, net)       # what goes on up the world is the form the Eye would keep
    said = table(rows)
    (RESULTS.parent / "PLUG.md").write_text("# Concepts alone and with lower concepts plugged in\n\n" + said + "\n", encoding="utf-8")
    say(said)
    return rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]))
