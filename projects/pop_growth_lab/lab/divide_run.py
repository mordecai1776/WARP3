# WARP3/projects/pop_growth_lab/lab/divide_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/divide_run.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.divide_run <seconds> <seeds>).
#  Uses      : lab/divide.py (taught_watched, taker, NodeSays, which_of), lab/concept_world.py (WORLD, levels,
#              concept, Learned, Plugged), lab/plug_run.py (taught), lab/description.py, lab/cost.py (Cost, beats),
#              lab/tasks.py (Task); stdlib json, math, sys, time, pathlib.
#  Description:
#    DIVIDE A HIDDEN CONCEPT OUT, PUT IT BACK IN THE EYE'S WAY, AND TRY IT EVERYWHERE. For each seed:
#      1. every concept of the world is taught alone, watched;
#      2. for each concept that truly has parts: the node that took up the load at its biggest step is found;
#         what that node says is taught to an Eye hidden concept pair (reading the piece alone); it is said which
#         known concept the hidden one matches on pieces never shown (was a real part found?);
#      3. the parent is taught again with the hidden concept plugged in as the Eye's tags do, and the two are set
#         side by side by description length (the parent alone; the parent with the part, the part's weights
#         counted once) and by right, weights and work;
#      4. the hidden concept is offered to every other concept of the world the same way; where it lowers that
#         concept's description length it is counted as used there.
#    Said and written (results/divide.jsonl); a table at the end (results/DIVIDE.md).
#  User intention (Andrew, 2026-11-27 20:11): "it can separated out lower concepts that can be used in other
#    places ... define out what substructures make said texture. Then we can try those substructures in other
#    places."; 20:23: "tried everywhere, and is treated like the ones in the eye."
# ============================================================================
"""Divide a part out of each concept, check it against the truth, plug it back, and offer it to the rest."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

from .concept_world import WIDTH, WORLD, Learned, Plugged, concept, levels
from .cost import Cost, beats
from .description import description_bits, model_bits
from .judge import pays
from .divide import NodeSays, part_taker, taker, taught_watched, which_of
from .plug_run import taught
from .tasks import Task

RESULTS = Path(__file__).resolve().parents[1] / "results" / "divide.jsonl"


def _bits(got: dict) -> dict:
    """Intention: a teaching's outcome with the bits an answer still costs beside its loss."""
    return {**got, "bits": got["loss"] / math.log(2)}


def table(rows: list) -> str:
    """Intention: for each concept a part was divided out of (the means over the seeds): which real concept the
    part matched, how well the hidden pair learned it, the parent alone beside the parent with the part (right,
    weights, description length with the part counted once), whether it was kept, and who else used it."""
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    lines = ["| divided out of | the part matches | on | hidden pair right | alone: right | weights | bits | with the part: right | weights | bits | kept | also used by |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for parent in sorted({r["parent"] for r in rows if r["kind"] == "divided"}):
        got = [r for r in rows if r["kind"] == "divided" and r["parent"] == parent]
        matches = max({r["matches"] for r in got}, key=lambda name: sum(1 for r in got if r["matches"] == name))
        used = {}
        for r in rows:
            if r["kind"] == "offered" and r["parent"] == parent and r["lower_bits"]:
                used[r["concept"]] = used.get(r["concept"], 0) + 1
        lines.append(f"| {parent} | {matches} ({sum(1 for r in got if r['matches'] == matches)} of {len(got)}) | {mean([r['agrees'] for r in got]):.2f} | "
                     f"{mean([r['hidden']['right'] for r in got]):.3f} | {mean([r['alone']['right'] for r in got]):.3f} | {mean([r['alone']['weights'] for r in got]):.0f} | "
                     f"{mean([r['alone_bits'] for r in got]):.0f} | {mean([r['with_part']['right'] for r in got]):.3f} | {mean([r['with_part']['weights'] for r in got]):.0f} | "
                     f"{mean([r['with_part_bits'] for r in got]):.0f} | {sum(1 for r in got if r['kept'])} of {len(got)} | "
                     f"{', '.join(f'{name} ({count})' for name, count in sorted(used.items())) or 'none'} |")
    skipped = [r for r in rows if r["kind"] == "not divided"]
    lines += ["", "kept / used = as right on pieces never shown (inside the noise) for fewer weights, the part's counted in where it is new (lab/judge.py). Bits decide nothing."]
    lines += ["", "bits = description length: the weights in use (the part's counted once) and the answers still to be said, over the taught pieces."]
    lines += [f"not divided: {r['parent']} seed {r['seed']} - {r['why']}" for r in skipped]
    return "\n".join(lines)


def main(seconds: float, seeds: int, say=print, pool: int | None = None, parents=None, offer_to=None) -> list:
    """Intention: every seed - the world alone, then for each parent the part divided out, plugged back and
    offered round; the time shared evenly over the teachings. `parents` and `offer_to` narrow it (a test's run)."""
    order = levels()
    parents = [name for name in order if WORLD[name][1]] if parents is None else list(parents)
    others = lambda parent: [name for name in (order if offer_to is None else offer_to) if name != parent]
    teachings = len(order) + sum(2 + len(others(parent)) for parent in parents)
    share, rows = seconds / (seeds * teachings), []
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        def keep(row: dict) -> None:
            row["when"] = time.strftime("%Y-%m-%d %H:%M:%S")
            rows.append(row)
            out.write(json.dumps(row) + "\n")
            out.flush()
        for seed in range(1, seeds + 1):
            alone = {}
            for name in order:
                task = concept(name, pool)
                net, got, readings = taught_watched(task, seed, share)
                alone[name] = (task, net, got, readings)
                keep({"kind": "alone", "concept": name, "seed": seed, **got})
                say(f"{time.strftime('%H:%M:%S')} seed {seed} {name} alone: right {got['right']:.3f}, nodes {got['nodes']}, weights {got['weights']}")
            for parent in parents:
                task, net, got, readings = alone[parent]
                pieces = task.pool
                unseen_rows = int(task.pieces(seed, False)[0].shape[0])
                # the node that looks most like a PART (lab/divide.py part_score); the node that took the load at the
                # biggest step was the whole answer every time (2026-11-28) and is used only when no node looks like a part
                found, score = part_taker(net, task, seed)
                level, index = found if found is not None else taker(readings, net)
                part_name = f"part of {parent} L{level}N{index}"
                part_task = NodeSays(task, net, level, index, part_name)
                if not part_task.splits(seed):
                    keep({"kind": "not divided", "parent": parent, "seed": seed, "why": "the node says the same of every piece"})
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} {parent}: node L{level}N{index} says the same of every piece - nothing to divide out")
                    continue
                part_net, part_got = taught(part_task, seed, share)
                matches, agrees, opposite = which_of(part_task, seed)
                hidden = Learned(part_name, part_task, part_net)
                with_task = Plugged(Task(parent, WIDTH, 2, WORLD[parent][0]), [hidden], pool)
                _with_net, with_got = taught(with_task, seed, share)
                with_got = _bits(with_got)
                alone_bits = description_bits(got["bits"], got["weights"], pieces)
                with_bits = description_bits(with_got["bits"], with_got["weights"], pieces) + model_bits(part_got["weights"], pieces)
                # THE DECISION (lab/judge.py): as right as the parent alone, for fewer weights with the part's counted in
                kept = pays(with_got["right"], got["right"], unseen_rows, with_got["weights"] + part_got["weights"], got["weights"])
                keep({"kind": "divided", "parent": parent, "seed": seed, "node": [level, index], "part": part_name, "part_score": score,
                      "matches": ("not " if opposite else "") + matches, "agrees": agrees, "true_parts": list(WORLD[parent][1]),
                      "hidden": part_got, "alone": got, "with_part": with_got, "alone_bits": alone_bits, "with_part_bits": with_bits,
                      "kept": kept})
                say(f"{time.strftime('%H:%M:%S')} seed {seed} {parent}: node L{level}N{index} divided out - it says {'not ' if opposite else ''}{matches} "
                    f"({agrees:.2f} of pieces; true parts: {' + '.join(WORLD[parent][1])}); hidden pair right {part_got['right']:.3f}; parent alone "
                    f"right {got['right']:.3f} weights {got['weights']} bits {alone_bits:.0f}; with the part right {with_got['right']:.3f} weights "
                    f"{with_got['weights']} bits {with_bits:.0f} -> {'kept' if kept else 'not kept'} (as right for fewer weights; bits decide nothing)")
                for other in others(parent):
                    o_task, _o_net, o_got, _o_readings = alone[other]
                    offered = Plugged(Task(other, WIDTH, 2, WORLD[other][0]), [hidden], pool)
                    _net, off_got = taught(offered, seed, share)
                    off_got = _bits(off_got)
                    was = description_bits(o_got["bits"], o_got["weights"], pieces)
                    now = description_bits(off_got["bits"], off_got["weights"], pieces)     # the part is already paid for where it was kept
                    ahead = beats(Cost("with", off_got["right"], off_got["weights"], off_got["spent"]),
                                  Cost("alone", o_got["right"], o_got["weights"], o_got["spent"]))
                    keep({"kind": "offered", "parent": parent, "part": part_name, "concept": other, "seed": seed, "alone": o_got,
                          "with_part": off_got, "alone_bits": was, "with_part_bits": now,
                          "lower_bits": pays(off_got["right"], o_got["right"], unseen_rows, off_got["weights"], o_got["weights"]), "ahead": ahead})
                    say(f"{time.strftime('%H:%M:%S')} seed {seed}   offered to {other}: right {o_got['right']:.3f} -> {off_got['right']:.3f}, weights "
                        f"{o_got['weights']} -> {off_got['weights']}, bits {was:.0f} -> {now:.0f}{' (used: as right for fewer weights)' if rows[-1]['lower_bits'] else ''}")
    said = table(rows)
    (RESULTS.parent / "DIVIDE.md").write_text("# Hidden concepts divided out, plugged back and offered round\n\n" + said + "\n", encoding="utf-8")
    say(said)
    return rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]))
