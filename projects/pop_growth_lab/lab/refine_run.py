# WARP3/projects/pop_growth_lab/lab/refine_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/refine_run.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.refine_run <seconds> <most> [state folder|-] [deliver]).
#  Uses      : lab/refine.py (Refined), lab/real.py (biggest_pairs, RealStuck), lab/best.py (config, read); torch;
#              stdlib json, sys, time, pathlib.
#  Description:
#    THE EYE'S BIGGEST KEPT PAIRS, EACH REFINED IN THE LAB. The pairs with the most nodes that hold rows of both
#    answers are taken, most nodes first, up to `most`; the time is shared evenly over them and over the ways
#    each is tried (lab/refine.py). For every pair it is said what each way came to against the pair as it is.
#    Where a way is better, the refined network's kept form is written to results/refined/<stem>.pt - a PROPOSAL
#    in the lab's own folder. The Eye's book is only read. Lines go to results/refine.jsonl, the table to
#    results/REFINE.md.
#  User intention (Andrew, 2026-11-27 22:51): "have the lab as a way to refine concept pairs."
# ============================================================================
"""Refine the Eye's biggest kept pairs on copies and write the better ones down as proposals."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import torch

from .best import config, read
from .real import RealStuck, biggest_pairs
from .refine import Refined

STATE = Path(__file__).resolve().parents[3] / "state"
RESULTS = Path(__file__).resolve().parents[1] / "results" / "refine.jsonl"


def both_answers(real) -> bool:
    """Intention: whether the pair's taught rows and its rows never shown each hold more than one answer - a
    pair that holds one answer only cannot show that a way is better."""
    return all(len({int(t.argmax()) for _x, t in rows}) > 1 for rows in (real.task.teach, real.task.unseen))


def table(rows: list) -> str:
    """Intention: every pair - as it is beside each way, and which way (if any) is the refined one."""
    ways = sorted({way for r in rows for way in r["ways"]})
    lines = ["| pair | rows never shown | as it is: right | weights | " + " | ".join(f"{way}: right | weights" for way in ways) + " | refined by |",
             "|---|---|---|---|" + "---|---|" * len(ways) + "---|"]
    for r in rows:
        lines.append(f"| {r['pair']} | {r['unseen_rows']} | {r['as_it_is']['right']:.3f} | {r['as_it_is']['weights']} | "
                     + " | ".join(f"{r['ways'][way]['right']:.3f}{'*' if r['ways'][way]['past_noise'] else ''} | {r['ways'][way]['weights']}" if way in r["ways"] else "- | -" for way in ways)
                     + f" | {r['best'] or 'nothing better'} |")
    lines += ["", f"Refined: {sum(1 for r in rows if r['best'])} of {len(rows)} pairs. * = the gain in right is past that reading's own noise.",
              "Better means at least as right on the rows never shown and no more weights, one of them truly better."]
    return "\n".join(lines)


def main(seconds: float, most: int, state: Path = STATE, say=print, seed: int = 1, deliver: bool = False) -> list:
    """Intention: take the pairs, share the time, refine each, write each line and each proposal as it comes.
    With `deliver` a proposal is also left in the Eye's inbox (<eye home>/refined_in/), where the Eye takes it in
    by its own hand and judges it in place (behemoth_eye/eye/refined_intake.py); without, it stays in the lab."""
    eye_home = Path(state) / "models" / "eye"
    known = read()["settings"]
    said_best = ", ".join(f"{name}={held['value']}" for name, held in known.items()) or "none yet - the Eye's own"
    reals = []
    for stem, _nodes in biggest_pairs(eye_home, 2 ** 30):  # fault: ok every pair's size note is read; only `most` usable ones are taken
        real = RealStuck(eye_home, stem, seed)
        if real.usable and both_answers(real):
            reals.append((stem, real))
        if len(reals) >= int(most):
            break
    rows, ways = [], 2 + bool(known)
    share = seconds / max(len(reals) * ways, 1)
    say(f"{time.strftime('%H:%M:%S')} {len(reals)} kept pairs to refine, {share:.0f} s a way; the lab's best settings: {said_best}")
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        for stem, real in reals:
            refined = Refined(real, seed, share, config(real.task))
            row = {**refined.row(), "stem": stem, "when": time.strftime("%Y-%m-%d %H:%M:%S")}
            proposal = refined.proposal()
            if proposal is not None:
                from behemoth_eye.eye.refined_intake import inbox, mark_of, row_mark
                pair_name = row["pair"].removeprefix("eye:").removesuffix(":normal")
                whole = {"pair": pair_name, "way": refined.best, "net": proposal, "taught": [row_mark(x) for x, _t in real.task.teach],
                         "lab": {"as_it_is": row["as_it_is"], "refined": row["ways"][refined.best], "unseen_rows": row["unseen_rows"]}}
                where = RESULTS.parent / "refined" / f"{stem}.pt"
                where.parent.mkdir(parents=True, exist_ok=True)
                torch.save(whole, where)
                row["proposal"] = str(where.name)
                if deliver:
                    inbox(eye_home).mkdir(parents=True, exist_ok=True)
                    torch.save(whole, inbox(eye_home) / mark_of(pair_name))
                    row["delivered"] = True
            rows.append(row)
            out.write(json.dumps(row) + "\n")
            out.flush()
            said = "; ".join(f"{way} {got['right']:.3f}/{got['weights']}" for way, got in row["ways"].items())
            say(f"{time.strftime('%H:%M:%S')} {row['pair']}: as it is {row['as_it_is']['right']:.3f}/{row['as_it_is']['weights']} (right/weights); {said} -> {row['best'] or 'nothing better'}")
    text = table(rows)
    (RESULTS.parent / "REFINE.md").write_text("# The Eye's kept pairs refined in the lab (proposals; the Eye is only read)\n\n" + text + "\n", encoding="utf-8")
    say(text)
    return rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] != "-" else STATE,
         deliver=len(sys.argv) > 4 and sys.argv[4] == "deliver")
