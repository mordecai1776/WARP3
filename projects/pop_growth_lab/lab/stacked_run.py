# WARP3/projects/pop_growth_lab/lab/stacked_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/stacked_run.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.stacked_run <seconds> <seeds> [concepts]).
#  Uses      : lab/stacked.py, lab/master_over_pairs.py (Master, Shared - BUILD_LOG 2843), lab/concept_world.py
#              (concept), lab/plug_run.py (taught), lab/modalities.py (POOL);
#              stdlib json, sys, time, pathlib.
#  Description:
#    STACKED AGAINST ONE. For each concept and seed: a concept pair for each modality, taught and read ONLY on its
#    own modality's rows - as wide as that modality, not the shared space (each from one node, to rest, the time
#    given the cap); one network taught on every modality evenly
#    (four times the cap - the same time in all); the raw concept's pair taught on the modality pairs' answers for
#    instances never in the held set. Both ways read on held instances (stacked.compared). Each written as it comes
#    (results/stacked.jsonl), a table at the end (results/STACKED.md).
#  User intention (Andrew, 2026-12-07 16:14): modality concepts feeding a higher pair for the raw concept, to keep the
#    system small; 16:16: "We also need all activated network pairs feed into the master as well" - after each seed's
#    concepts, a master reads every one of their pairs (master_over_pairs.py), results/MASTER.md.
# ============================================================================
"""Teach a concept stacked (one pair a modality, a raw pair above) and as one network; compare them."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from .concept_world import concept
from .modalities import POOL
from .plug_run import taught
from .stacked import NAMES, Instances, MasterPair, ModalityConcept, RawPair, compared

RESULTS = Path(__file__).resolve().parents[1] / "results" / "stacked.jsonl"


def one_seed(name: str, seed: int, seconds: float, say=print) -> dict:
    """Intention: both ways for one concept and seed, compared on held instances."""
    nets, alone = {}, {}
    for modality in NAMES:
        task = ModalityConcept(concept(name).rung, modality)
        nets[modality], got = taught(task, seed, seconds)
        alone[modality] = {"weights": got["weights"], "width": task.width, "right": got["right"]}
        say(f"  {modality}: right {got['right']:.3f}, weights {got['weights']}, ended {got['ended']}", flush=True)
    one, got = taught(concept(name), seed, seconds * len(NAMES))
    say(f"  one network: right {got['right']:.3f}, weights {got['weights']}, ended {got['ended']}", flush=True)
    task = concept(name)
    taught_set = Instances(task, POOL // len(NAMES), seed * 1000 + 1)
    held = Instances(task, POOL // len(NAMES), -(seed * 1000 + 1))
    raw = RawPair()
    taught_said = taught_set.said_by(nets)
    steps = raw.teach(taught_said, taught_set.is_it)
    master_pair = MasterPair()
    master_steps = master_pair.teach(taught_said, raw, taught_set.is_it)
    return ({"concept": name, "seed": seed, "raw_steps": steps, "master_pair_steps": master_steps,
             "modality_weights": alone,
             **compared(nets, one, raw, held, master=master_pair), "when": time.strftime("%Y-%m-%d %H:%M:%S")}, (nets, raw))


def table(rows: list) -> str:
    """Intention: each concept (the means over seeds): both ways with all modalities there, one there, over every
    set, and their weights."""
    mean = lambda values: sum(values) / len(values)
    lines = ["| concept | way | all there | one there | every set | " + " | ".join(NAMES) + " | weights |",
             "|---|---|---|---|---|" + "---|" * len(NAMES) + "---|"]
    for name in dict.fromkeys(row["concept"] for row in rows):
        got = [row for row in rows if row["concept"] == name]
        for way in ("stacked", "one"):
            cells = [f"{mean([r[way]['by_modality'][m] for r in got]):.3f}" for m in NAMES]
            lines.append(f"| {name} | {way} | {mean([r[way]['all_there'] for r in got]):.3f} | "
                         f"{mean([r[way]['one_there'] for r in got]):.3f} | {mean([r[way]['every_set'] for r in got]):.3f} | "
                         + " | ".join(cells) + f" | {mean([r[way]['weights'] for r in got]):.0f} |")
    return "\n".join(lines)


def master_seed(kept: dict, seed: int, say=print) -> dict:
    """Intention (BUILD_LOG 2843, closes 2832.2): every activated pair of the seed's concepts feeds one master; it is
    read beside each concept's own raw pair on instances never shown."""
    from .master_over_pairs import Master, Shared, compared as master_compared
    names = list(kept)
    taught_set = Shared(names, POOL // len(NAMES), seed * 1000 + 3)
    held = Shared(names, POOL // len(NAMES), -(seed * 1000 + 3))
    width = len(names) * (len(NAMES) + 1) + len(NAMES)
    master = Master(names, width)
    steps = master.teach(kept, taught_set)
    said = master_compared(kept, master, held)
    for name, got in said.items():
        say(f"  master {name}: all {got['master_all']:.3f} (raw {got['raw_all']:.3f}), one {got['master_one']:.3f} "
            f"(raw {got['raw_one']:.3f})", flush=True)
    return {"seed": seed, "master_steps": steps, "master_weights": master.weights(), "concepts": said,
            "when": time.strftime("%Y-%m-%d %H:%M:%S")}


def master_table(rows: list) -> str:
    """Intention: each concept (the means over seeds): the master and the concept's own raw pair, all there and one."""
    mean = lambda values: sum(values) / len(values)
    lines = ["| concept | master, all there | raw pair, all there | master, one there | raw pair, one there |",
             "|---|---|---|---|---|"]
    for name in rows[0]["concepts"] if rows else []:
        cell = lambda key: f"{mean([r['concepts'][name][key] for r in rows]):.3f}"
        lines.append(f"| {name} | {cell('master_all')} | {cell('raw_all')} | {cell('master_one')} | {cell('raw_one')} |")
    if rows:
        lines.append(f"\nMaster weights: {rows[0]['master_weights']}.")
    return "\n".join(lines)


def main(seconds: float, seeds: int, concepts=("corner", "a_mid"), say=print) -> list:
    """Intention: every concept and seed, written as each comes; after each seed's concepts, the master over all of
    their pairs; the tables at the end."""
    rows, masters = [], []
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        for seed in range(1, seeds + 1):
            kept = {}
            for name in concepts:
                say(f"{time.strftime('%H:%M:%S')} {name} seed {seed}", flush=True)
                row, kept[name] = one_seed(name, seed, seconds, say)
                rows.append(row)
                out.write(json.dumps(row) + "\n")
                out.flush()
                say(f"  stacked: all {row['stacked']['all_there']:.3f}, one {row['stacked']['one_there']:.3f}, weights "
                    f"{row['stacked']['weights']}; one network: all {row['one']['all_there']:.3f}, one "
                    f"{row['one']['one_there']:.3f}, weights {row['one']['weights']}", flush=True)
            masters.append(master_seed(kept, seed, say))
            out.write(json.dumps({"master": masters[-1]}) + "\n")
            out.flush()
    said = table(rows)
    (RESULTS.parent / "MASTER.md").write_text("# Every activated pair into the master, beside each raw pair\n\n"
                                              + master_table(masters) + "\n", encoding="utf-8")
    (RESULTS.parent / "STACKED.md").write_text("# A raw concept over concepts in each modality, beside one network\n\n"
                                               + said + "\n", encoding="utf-8")
    say(said)
    return rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]), tuple(sys.argv[3].split(",")) if len(sys.argv) > 3 else ("corner", "a_mid"))
