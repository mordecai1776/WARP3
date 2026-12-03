# WARP3/projects/pop_growth_lab/lab/relate.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/relate.py
#  Used by   : the lab chain (python -m pop_growth_lab.lab.relate [state folder]); tests.
#  Uses      : lab/refine_run.py (RESULTS: the refined pairs' lines), lab/real.py (RealStuck, read only);
#              behemoth_eye/eye/keep_if_better.py (share_noise); stdlib json, sys, pathlib.
#  Description:
#    WHAT IS BETTER TO RELATE A REFINED PAIR TO. "Better" needs something to be better than. For every pair the
#    lab refined, three things it could be related to are set side by side, all on the same rows never shown:
#      one answer  - the share right from always saying the commoner answer (knowing nothing);
#      as it is    - the pair's own kept network;
#      fresh       - a new network taught from one node for the same time.
#    For each it is said how often it is the strongest (the hardest to beat), how often it is not even above
#    "one answer" by more than its noise (then it is no yardstick: beating it shows nothing), and how big the
#    refined pair's gain looks against it. The better thing to relate to is the one that is strongest most often
#    and sound most often; and for any one pair, the strongest of the three - a gain that only beats a weak one
#    is not a gain. Written to results/RELATE.md. The Eye's book is only read.
#  User intention (Andrew, 2026-11-28 00:41): "Do a measure of what is better to relate to".
# ============================================================================
"""Measure which yardstick a refined pair is better related to: one answer, the pair as it is, or a fresh one."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import refine_run

REFERENCES = ("one answer", "as it is", "fresh from one node")


def one_answer(wanted: list) -> float:
    """Intention: the share right from always saying the commoner answer of these rows."""
    tops = [int(t.argmax()) for t in wanted]
    return max(tops.count(top) for top in set(tops)) / len(tops) if tops else float("nan")


def related(row: dict, base: float) -> dict:
    """Intention: one refined pair against each thing it could be related to - each one's share right, whether
    it is sound (above "one answer" by more than its own noise), which is strongest, and the refined pair's gain
    against each."""
    from behemoth_eye.eye.keep_if_better import share_noise
    rows = int(row["unseen_rows"])
    right = {"one answer": base, "as it is": row["as_it_is"]["right"], "fresh from one node": row["ways"]["fresh from one node"]["right"]}
    refined = row["ways"][row["best"]]["right"] if row.get("best") else None
    noise = share_noise(base, rows) or 0.0
    return {"pair": row["pair"], "rows": rows, "right": right, "refined": refined,
            "sound": {name: name == "one answer" or right[name] - base > noise for name in REFERENCES},
            "strongest": max(REFERENCES, key=lambda name: right[name]),
            "gain": {name: None if refined is None else refined - right[name] for name in REFERENCES}}


def table(found: list) -> str:
    """Intention: for each thing to relate to - how often strongest, how often sound, the mean gain seen against
    it; then every pair."""
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    lines = ["| related to | strongest in | sound in (above one answer past the noise) | mean share right | mean gain of the refined pair against it |", "|---|---|---|---|---|"]
    for name in REFERENCES:
        gains = [f["gain"][name] for f in found if f["gain"][name] is not None]
        lines.append(f"| {name} | {sum(1 for f in found if f['strongest'] == name)} of {len(found)} | {sum(1 for f in found if f['sound'][name])} of {len(found)} | "
                     f"{mean([f['right'][name] for f in found]):.3f} | {mean(gains):+.3f} ({len(gains)} refined) |")
    against_strongest = [f["refined"] - f["right"][f["strongest"]] for f in found if f["refined"] is not None]
    lines += ["", f"Against the strongest of the three for each pair, the refined pairs' mean gain is {mean(against_strongest):+.3f}; "
                  f"{sum(1 for gain in against_strongest if gain > 0)} of {len(against_strongest)} are above it.", "",
              "| pair | rows | one answer | as it is | fresh | refined | strongest |", "|---|---|---|---|---|---|---|"]
    for f in found:
        lines.append(f"| {f['pair']} | {f['rows']} | {f['right']['one answer']:.3f} | {f['right']['as it is']:.3f}{'' if f['sound']['as it is'] else ' (not sound)'} | "
                     f"{f['right']['fresh from one node']:.3f}{'' if f['sound']['fresh from one node'] else ' (not sound)'} | "
                     f"{'-' if f['refined'] is None else format(f['refined'], '.3f')} | {f['strongest']} |")
    return "\n".join(lines)


def main(state: Path = refine_run.STATE, say=print) -> list:
    """Intention: every pair in the refine run's lines (its newest line), related; said and written."""
    from .real import RealStuck
    newest = {}
    try:
        for line in refine_run.RESULTS.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            newest[row["stem"]] = row
    except OSError:  # fault: ok no pair has been refined yet: the table is empty
        pass
    found, eye_home = [], Path(state) / "models" / "eye"
    for stem, row in newest.items():
        real = RealStuck(eye_home, stem, 1)
        if real.usable:
            found.append(related(row, one_answer([t for _x, t in real.task.unseen])))
    text = table(found)
    (refine_run.RESULTS.parent / "RELATE.md").write_text("# What a refined pair is better related to\n\n" + text + "\n", encoding="utf-8")
    say(text)
    return found


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else refine_run.STATE)
