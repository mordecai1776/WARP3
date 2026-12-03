# WARP3/projects/pop_growth_lab/lab/mix_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/mix_run.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.mix_run <seconds> <seeds> [concepts]).
#  Uses      : lab/concept_world.py (concept), lab/modalities.py (MODALITIES, right_by_modality), lab/plug_run.py
#              (taught); stdlib itertools, json, sys, time, pathlib.
#  Description:
#    A CONCEPT MET IN DIFFERENT AMOUNTS AND COMBINATIONS OF MODALITIES. The same concept is taught - one node,
#    the network's own growth, the same time - under every mix of this kind:
#      even            - all four alike;
#      only <one>      - one modality alone (four mixes);
#      <one> + <other> - two alike, the other two never (six);
#      mostly <one>    - one far more than the others, which are still met a little (four).
#    Each is then measured on pieces never shown, spread evenly over ALL four modalities: how right over all, and
#    for each modality apart - so it shows what a concept taught in some modalities does in the ones it met
#    little or never, and what each mix costs in weights and work. Said and written (results/mix.jsonl); a table
#    at the end (results/MIX.md).
#  User intention (Andrew, 2026-11-27 20:27): "we need to account for concepts being in different amounts and
#    combinations of modalities."
# ============================================================================
"""Teach one concept under many mixes of modalities and read it in each modality apart."""
from __future__ import annotations

import itertools
import json
import sys
import time
from pathlib import Path

from .concept_world import concept
from .modalities import MODALITIES, right_by_modality
from .plug_run import taught

RESULTS = Path(__file__).resolve().parents[1] / "results" / "mix.jsonl"
MOSTLY = 4.0   # fault: ok how many times more the main modality is met than each other one in a "mostly" mix - one skew to look at


def mixes() -> dict:
    """Intention: every mix by its name - even, each one alone, each two, each one mostly."""
    names, out = list(MODALITIES), {"even": {name: 1.0 for name in MODALITIES}}
    for one in names:
        out[f"only {one}"] = {one: 1.0}
    for one, other in itertools.combinations(names, 2):
        out[f"{one} + {other}"] = {one: 1.0, other: 1.0}
    for one in names:
        out[f"mostly {one}"] = {name: (MOSTLY if name == one else 1.0) for name in names}
    return out


def table(rows: list) -> str:
    """Intention: each concept under each mix (the means over the seeds): right over all, right in each modality -
    marked * where the concept was never taught in it - and its weights and work."""
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    names, by = list(MODALITIES), {}
    for row in rows:
        by.setdefault((row["concept"], row["mix"]), []).append(row)
    lines = ["| concept | mix | right | " + " | ".join(names) + " | weights | work |", "|---|---|---|" + "---|" * len(names) + "---|---|"]
    for (name, mix), got in by.items():
        cells = []
        for modality in names:
            taught_in = got[0]["shares"].get(modality, 0.0) > 0
            cells.append(f"{mean([r['by_modality'][modality] for r in got]):.3f}{'' if taught_in else ' *'}")
        lines.append(f"| {name} | {mix} | {mean([r['right'] for r in got]):.3f} | " + " | ".join(cells) +
                     f" | {mean([r['weights'] for r in got]):.0f} | {mean([r['spent'] for r in got]):.0f} |")
    lines += ["", "\\* the concept was never taught in this modality"]
    return "\n".join(lines)


def main(seconds: float, seeds: int, concepts=("corner", "a_mid"), say=print, pool: int | None = None, only=None) -> list:
    """Intention: every concept, mix and seed, the time shared evenly; each said and written; the table at the end.
    `only` keeps the mixes named (a test's short run)."""
    every = {name: mix for name, mix in mixes().items() if only is None or name in only}
    share, rows = seconds / (len(concepts) * len(every) * seeds), []
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        for name in concepts:
            for mix_name, shares in every.items():
                for seed in range(1, seeds + 1):
                    task = concept(name, pool, mix=shares)
                    net, got = taught(task, seed, share)
                    row = {"concept": name, "mix": mix_name, "shares": shares, "task": task.name, "seed": seed, **got,
                           "by_modality": right_by_modality(net, task, seed), "when": time.strftime("%Y-%m-%d %H:%M:%S")}
                    rows.append(row)
                    out.write(json.dumps(row) + "\n")
                    out.flush()
                    say(f"{time.strftime('%H:%M:%S')} {name} [{mix_name}] seed {seed}: right {got['right']:.3f} ("
                        + ", ".join(f"{m} {r:.3f}" for m, r in row["by_modality"].items()) + f"), nodes {got['nodes']}, weights {got['weights']}")
    said = table(rows)
    (RESULTS.parent / "MIX.md").write_text("# A concept met in different amounts and combinations of modalities\n\n" + said + "\n", encoding="utf-8")
    say(said)
    return rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]), tuple(sys.argv[3].split(",")) if len(sys.argv) > 3 else ("corner", "a_mid"))
