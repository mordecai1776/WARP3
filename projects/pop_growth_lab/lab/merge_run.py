# WARP3/projects/pop_growth_lab/lab/merge_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/merge_run.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.merge_run <seconds> <seeds>).
#  Uses      : lab/merge.py (LOWEST, USERS, concept, rung_of, proposal, merged, under), lab/concept_world.py
#              (Learned, Plugged), lab/plug_run.py (taught), lab/description.py (model_bits); stdlib itertools,
#              json, math, sys, time, pathlib.
#  Description:
#    ARE CONCEPTS THAT ARE THE SAME THING MERGED, THE OTHERS LEFT APART, AND DO THE NAMES STILL WORK? Each seed:
#      1. every lowest concept is taught alone (some are truly the same, the opposite, or only near - merge.py);
#      2. every two are weighed for merging by description length; the ones that save bits are merged;
#      3. each concept that uses a lower one is taught twice: with every part's OWN pair plugged in, and with
#         the parts as they stand after merging (a merged-away name answered by its carrying pair).
#    Said and written (results/merge.jsonl); a table at the end (results/MERGE.md): every two with the truth
#    beside the decision; the weights of the lowest concepts before and after; the users both ways.
#  User intention (Andrew, 2026-11-27 20:11): "should try to merge concepts when possible, but keep a level of
#    separation down to the concept level."
# ============================================================================
"""Teach, weigh every two concepts for merging, merge, and check the merged names still work plugged in."""
from __future__ import annotations

import itertools
import json
import math
import sys
import time
from pathlib import Path

from .concept_world import Learned, Plugged
from .merge import LOWEST, USERS, concept, merged, proposal, rung_of, under
from .plug_run import taught

RESULTS = Path(__file__).resolve().parents[1] / "results" / "merge.jsonl"


def table(rows: list) -> str:
    """Intention: every two concepts - how often merged over the seeds, the mean saving, how alike they answer,
    and what they truly are; then the lowest concepts' weights before and after; then each user both ways."""
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    lines = ["| the two | truly | answer alike | merged | turned over | mean weights saved where merged |", "|---|---|---|---|---|---|"]
    weighed = [r for r in rows if r["kind"] == "weighed"]
    for a, b in sorted({(r["a"], r["b"]) for r in weighed}):
        got = [r for r in weighed if (r["a"], r["b"]) == (a, b)]
        truly = "; ".join(f"{name}: {LOWEST[name][1]}" for name in (a, b) if LOWEST[name][1] != "itself") or "two different things"
        lines.append(f"| {a} + {b} | {truly} | {mean([r['agree'] for r in got]):.2f} | {sum(1 for r in got if r['taken'])} of {len(got)} | "
                     f"{sum(1 for r in got if r['taken'] and r['opposite'])} | {mean([r['saving'] for r in got if r['merge']] or [0]):.0f} |")
    whole = [r for r in rows if r["kind"] == "whole"]
    lines += ["", f"The lowest concepts' weights, apart: {mean([r['weights_apart'] for r in whole]):.0f}; after merging: "
                  f"{mean([r['weights_merged'] for r in whole]):.0f} (pairs: {mean([r['pairs_apart'] for r in whole]):.1f} -> {mean([r['pairs_merged'] for r in whole]):.1f}).", "",
              "| the user | parts | with each part's own pair: right | weights | with the parts as merged: right | weights |", "|---|---|---|---|---|---|"]
    used = [r for r in rows if r["kind"] == "user"]
    for name in sorted({r["concept"] for r in used}):
        got = {way: [r for r in used if r["concept"] == name and r["way"] == way] for way in ("own", "merged")}
        lines.append(f"| {name} | {' + '.join(USERS[name][1])} | {mean([r['right'] for r in got['own']]):.3f} | {mean([r['weights'] for r in got['own']]):.0f} | "
                     f"{mean([r['right'] for r in got['merged']]):.3f} | {mean([r['weights'] for r in got['merged']]):.0f} |")
    return "\n".join(lines)


def main(seconds: float, seeds: int, say=print, pool: int | None = None) -> list:
    """Intention: every seed - the lowest concepts, the weighing, the merge, the users both ways; the time shared
    evenly over the teachings."""
    share, rows = seconds / (seeds * (len(LOWEST) + 2 * len(USERS))), []
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        def keep(row: dict) -> None:
            row["when"] = time.strftime("%Y-%m-%d %H:%M:%S")
            rows.append(row)
            out.write(json.dumps(row) + "\n")
            out.flush()
        for seed in range(1, seeds + 1):
            learned, got = {}, {}
            for name in LOWEST:
                task = concept(name, pool)
                net, came = taught(task, seed, share)
                learned[name], got[name] = Learned(name, task, net), {**came, "bits": came["loss"] / math.log(2)}
                keep({"kind": "alone", "concept": name, "seed": seed, **got[name]})
                say(f"{time.strftime('%H:%M:%S')} seed {seed} {name} alone: right {came['right']:.3f}, weights {came['weights']}")
            pieces = learned["a_high"].task.pool
            proposals = [proposal(learned[a], learned[b], got, seed, pieces) for a, b in itertools.combinations(LOWEST, 2)]
            away = merged(proposals)
            for p in proposals:
                gone = p["b"] if p["carrier"] == p["a"] else p["a"]
                taken = away.get(gone) == (p["carrier"], p["opposite"])
                keep({"kind": "weighed", "seed": seed, **p, "taken": taken})
                if p["merge"]:
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} {p['a']} + {p['b']}: answer alike {p['agree']:.2f}; merged saves {p['saving']:.0f} weights "
                        f"(carried by {p['carrier']}{', turned over' if p['opposite'] else ''}){'' if taken else ' - not taken, one of them is already merged'}")
            kept = [name for name in LOWEST if name not in away]
            keep({"kind": "whole", "seed": seed, "away": {name: list(by) for name, by in away.items()}, "pairs_apart": len(LOWEST),
                  "pairs_merged": len(kept), "weights_apart": sum(got[name]["weights"] for name in LOWEST),
                  "weights_merged": sum(got[name]["weights"] for name in kept)})
            say(f"{time.strftime('%H:%M:%S')} seed {seed} merged away: {', '.join(f'{n} into {c}' + (' (turned over)' if o else '') for n, (c, o) in away.items()) or 'nothing'}")
            for name, (_rule, parts) in USERS.items():
                for way, lowers in (("own", [learned[part] for part in parts]), ("merged", [under(part, learned, away) for part in parts])):
                    _net, came = taught(Plugged(rung_of(name), lowers, pool), seed, share)
                    keep({"kind": "user", "concept": name, "way": way, "seed": seed, **came})
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} {name} with {'each part its own pair' if way == 'own' else 'the parts as merged'}: "
                        f"right {came['right']:.3f}, weights {came['weights']}")
    text = table(rows)
    (RESULTS.parent / "MERGE.md").write_text("# Concepts merged by description length, each keeping its name\n\n" + text + "\n", encoding="utf-8")
    say(text)
    return rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]))
