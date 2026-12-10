# WARP3/projects/single_point_of_truth/spot/flat_kind.py
#
# ============================================================================
#  Pathway   : WARP3/projects/single_point_of_truth/spot/flat_kind.py
#  Used by   : `python -m spot.flat_kind <rows.jsonl> ...` (writes results/FLAT_KIND.md);
#              tests/test_flat_because_sure_is_told_from_flat_because_empty.py.
#  Uses      : the rows written by state/diagnostics/kg35/pictures_ladder.py (taught/held finds and labels, void,
#              alarms, by depth); (stdlib) json, sys, pathlib.
#  Description:
#    FLAT BECAUSE SURE, OR FLAT BECAUSE EMPTY. Andrew (2026-12-08 22:35) reads a curve going flat as the point
#    sought - all uncertainty ruled out. A network under weight decay went flat the other way: every weight pulled
#    to nought, so it answers nothing about anything (BUILD_LOG 2767 notes). Each row is read as:
#      empty  - every score is exactly what a network that answers nothing gives: finds 0.5 (chance), label,
#               void and alarm 0. Not a number chosen: what a map of noughts scores.
#      sure   - it tells everything apart with nothing left in doubt: it finds its figure in every taught and every
#               new picture (finds 1.0), and scores void and unseen figures below nought.
#      moving - anything else.
#    And each run is read over its depths: its last change against every change before it - "steady" when the
#    last step moved its scores less than any earlier step did (its own history decides, nothing set), else
#    "still moving". So a run that went flat says which flat it is.
#  User intention (Andrew, 2026-12-08 22:35): "gone flat. That should be the real value we're seeking towards.
#    Going flat means all of the uncertainty in the equation has been ruled out." (2026-12-09 15:01): "Quit leaveing
#    tings not done get it done" (closes 2832.5).
# ============================================================================
"""Whether a network that went flat is sure, or empty."""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Intention: what each score is for a network whose every answer is nought - finds is an area under a curve, so
# chance is a half; the others are the answer itself.
NOTHING = {"taught_finds": 0.5, "held_finds": 0.5, "taught_label": 0.0, "held_label": 0.0, "void": 0.0,
           "alarm_figure": 0.0, "alarm_surface": 0.0}
SCORES = tuple(NOTHING)


def kind(row: dict) -> str:
    """Intention: empty, sure or moving, for one row."""
    if all(float(row.get(k, -9)) == v for k, v in NOTHING.items()):
        return "empty"
    if float(row["taught_finds"]) == 1.0 and float(row["held_finds"]) == 1.0 and float(row["void"]) < 0.0 \
            and float(row["alarm_figure"]) < 0.0:
        return "sure"
    return "moving"


def runs(rows: list) -> dict:
    """Intention: the rows of each run - one taught figure, picture count, node count, weight decay - by depth."""
    out = {}
    for row in rows:
        key = (row.get("truth"), row.get("pictures"), row.get("n_nodes"), row.get("weight_decay"), row.get("seed_index"))
        out.setdefault(key, {})[int(row["depth"])] = row
    return {key: [by[d] for d in sorted(by)] for key, by in out.items()}


def steadiness(ordered: list) -> str:
    """Intention: "steady" when the last step moved the scores less than any earlier step, else "still moving";
    "too few rows" with fewer than three."""
    if len(ordered) < 3:
        return "too few rows"
    moved = [sum(abs(float(b[k]) - float(a[k])) for k in SCORES) for a, b in zip(ordered, ordered[1:])]
    return "steady" if moved[-1] < min(moved[:-1]) else "still moving"


def page(rows: list) -> str:
    """Intention: each run - where it ended, what kind its last row is, whether it is steady, and the first depth it
    was sure or empty."""
    lines = ["# Flat because sure, or flat because empty", "",
             "| figure | pictures | nodes | weight decay | seed | last depth | last row | steady? | first sure | first empty |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for key, ordered in sorted(runs(rows).items(), key=lambda kv: tuple(str(v) for v in kv[0])):
        first = lambda wanted: next((r["depth"] for r in ordered if kind(r) == wanted), "-")
        lines.append("| " + " | ".join(str(v) for v in key) + f" | {ordered[-1]['depth']} | {kind(ordered[-1])} | "
                     f"{steadiness(ordered)} | {first('sure')} | {first('empty')} |")
    return "\n".join(lines) + "\n"


def read_rows(paths) -> list:
    """Intention: every row of the given files that parses (a .out.txt file may hold other lines)."""
    rows = []
    for path in paths:
        text = Path(path).read_text(encoding="utf-8", errors="replace")   # a row file, one JSON row a line
        for line in text.splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and "depth" in row and all(k in row for k in SCORES):
                rows.append(row)
    return rows


if __name__ == "__main__":
    said = page(read_rows(sys.argv[1:]))
    out = Path(__file__).resolve().parents[1] / "results" / "FLAT_KIND.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(said, encoding="utf-8")
    print(said)
