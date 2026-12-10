# WARP3/projects/single_point_of_truth/spot/alarm_order.py
#
# ============================================================================
#  Pathway   : WARP3/projects/single_point_of_truth/spot/alarm_order.py
#  Used by   : `python -m spot.alarm_order <rows.jsonl> ...` (writes results/ALARM_ORDER.md);
#              tests/test_false_alarms_are_grouped_broken_down_and_ordered.py.
#  Uses      : spot/solids.py (geometry, dimension, orientation_dimension, random_rotation, ALL_FIGURES - each figure's
#              own measured make-up); the alarm rows written by state/diagnostics/kg35/pictures_ladder.py
#              (alarm_by_figure, pictures, depth, truth); numpy; (stdlib) json, sys, itertools, pathlib.
#  Description:
#    THE FALSE ALARMS, GROUPED, BROKEN DOWN AND PUT IN ORDER - steps 2 to 5 of Andrew's five (BUILD_LOG 2776 kept
#    each alarm, step 1). An alarm is how much a network taught one figure called an unseen figure its own.
#      group     - figures whose alarms rise and fall together over every run and depth are one group: each figure
#                  is joined to the figure its alarms follow most closely, and the joined chains are the groups.
#                  Nothing is set: the alarms decide.
#      break down - each figure's make-up is measured from its own geometry: its dimension, corners, edges, whether
#                  it is curved, and the corners of its outline as seen (the most common outline over turns). For each
#                  group, the parts every member shares with the taught figure are what that group's alarm is made of
#                  (the cube's outline is a hexagon: the hexagon shares the outline).
#      order     - the groups in the order the network first calls them its own: the fewest pictures at which a
#                  member's alarm rises above nought, then how strongly.
#      synthesize - each shared part becomes a named candidate concept of the taught figure ("outline of 6 corners"),
#                  with the groups that show it - the parts the figure is made of, found from what it is mistaken for.
#  User intention (Andrew, 2026-12-07 01:20): "Each one of those false alarms is a representation of what is there.
#    It can be classified, it can be broken down, it can be synthesized. The same way, there are is. The main thing is
#    we need to break things down and get things in order." (2026-12-09 15:01): "Quit leaveing tings not done get it
#    done" (closes 2832.3).
# ============================================================================
"""False alarms grouped by how they move, broken down into shared parts, put in order, and named as concepts."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np


def _hull_corners(points: np.ndarray) -> int:
    """Intention: how many corners the outline of these 2-D points has (the convex hull, straight runs not counted)."""
    pts = sorted(set(map(tuple, np.round(points, 9))))
    if len(pts) < 3:
        return len(pts)
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 1e-12:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 1e-12:
            upper.pop()
        upper.append(p)
    return len(lower) + len(upper) - 2


class Parts:
    """Intention: one figure's make-up, measured from its own geometry."""

    def __init__(self, name: str, turns: int) -> None:
        """Intention: dimension, corners, edges, curved or not, and its outline's corners as most often seen over
        `turns` random turns (the same turns for every figure)."""
        from spot import solids
        vertices, edges = solids.geometry(name)
        vertices = np.asarray(vertices, dtype=float)
        self.name = name
        self.curved = name in solids.CURVED
        rng = np.random.default_rng(0)
        seen = []
        for _ in range(int(turns)):
            dim = solids.orientation_dimension(name)
            rot = np.asarray(solids.random_rotation(rng, dim), dtype=float)
            flat = (np.pad(vertices, ((0, 0), (0, max(0, dim - vertices.shape[1]))))[:, :dim] @ rot.T)[:, :2]
            seen.append(_hull_corners(flat))
        self.values = {"dimension": solids.dimension(name), "corners": len(vertices), "edges": len(edges),
                       "curved": self.curved, "outline": "round" if self.curved else Counter(seen).most_common(1)[0][0]}

    def shared_with(self, other: "Parts") -> dict:
        """Intention: the parts this figure has the same as the other."""
        return {k: v for k, v in self.values.items() if other.values.get(k) == v}


class AlarmRows:
    """Intention: the kept alarm rows of one taught figure - each figure's alarm over every run and depth."""

    def __init__(self, rows: list) -> None:
        """Intention: only rows that kept each alarm; one taught figure."""
        rows = [r for r in rows if isinstance(r.get("alarm_by_figure"), dict)]
        truths = {r["truth"] for r in rows}
        if len(truths) != 1:
            raise ValueError(f"alarm rows of one taught figure are read together, not {sorted(truths)}")
        self.truth, self.rows = truths.pop(), rows
        self.figures = sorted({f for r in rows for f in r["alarm_by_figure"]})

    def series(self, figure: str) -> np.ndarray:
        """Intention: one figure's alarm on every row, in the rows' order."""
        return np.asarray([float(r["alarm_by_figure"].get(figure, np.nan)) for r in self.rows])

    def first_rise(self, figure: str):
        """Intention: the fewest pictures at which this figure's alarm was above nought, and its strongest alarm
        there; None when it never was."""
        up = [(int(r["pictures"]), float(r["alarm_by_figure"][figure])) for r in self.rows
              if float(r["alarm_by_figure"].get(figure, -1.0)) > 0.0]
        if not up:
            return None
        fewest = min(p for p, _a in up)
        return fewest, max(a for p, a in up if p == fewest)


class Groups:
    """Intention: figures whose alarms move together - two figures are one group when each is the other's closest
    follower (a chain of closest links would pull every figure into one group)."""

    def __init__(self, alarms: AlarmRows) -> None:
        """Intention: the closeness of every two figures' alarms, and the groups the closest joins make."""
        names = alarms.figures
        table = np.stack([alarms.series(n) for n in names])
        table = np.where(np.isnan(table), np.nanmean(table, axis=1, keepdims=True), table)
        centred = table - table.mean(axis=1, keepdims=True)
        spread = np.linalg.norm(centred, axis=1, keepdims=True)
        close = (centred / np.where(spread > 0, spread, 1.0)) @ (centred / np.where(spread > 0, spread, 1.0)).T
        np.fill_diagonal(close, -np.inf)
        parent = list(range(len(names)))

        def root(i: int) -> int:
            """Intention: the group a figure is in."""
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        best = [int(np.argmax(close[i])) for i in range(len(names))]
        for i, j in enumerate(best):
            if best[j] == i:
                parent[root(i)] = root(j)
        found = {}
        for i, name in enumerate(names):
            found.setdefault(root(i), []).append(name)
        self.groups = sorted(found.values())


class AlarmOrder:
    """Intention: the whole reading - groups, what each shares with the taught figure, their order, the concepts."""

    def __init__(self, rows: list, turns: int) -> None:
        """Intention: the rows read, every figure's make-up measured, the groups made."""
        self.alarms = AlarmRows(rows)
        self.truth = Parts(self.alarms.truth, turns)
        self.parts = {f: Parts(f, turns) for f in self.alarms.figures}
        self.groups = Groups(self.alarms).groups

    def ordered(self) -> list:
        """Intention: each group with when it first fires, how strongly, and what all of it shares with the taught
        figure - those that fire first, at the fewest pictures, first; those that never fire last."""
        out = []
        for members in self.groups:
            rises = [self.alarms.first_rise(m) for m in members]
            fired = [r for r in rises if r is not None]
            first = min((p for p, _a in fired), default=None)
            strongest = max((a for p, a in fired if p == first), default=None)
            shared = None
            for m in members:
                mine = self.parts[m].shared_with(self.truth)
                shared = mine if shared is None else {k: v for k, v in shared.items() if mine.get(k) == v}
            mean = float(np.nanmean(np.concatenate([self.alarms.series(m) for m in members])))
            out.append({"members": members, "first_pictures": first, "strongest_then": strongest,
                        "mean_alarm": round(mean, 4), "shares_with_taught": shared or {},
                        "each_shares": {m: self.parts[m].shared_with(self.truth) for m in members}})
        never = 10 ** 9   # fault: ok sorts groups that never fired after every group that did
        return sorted(out, key=lambda g: (g["first_pictures"] if g["first_pictures"] is not None else never,
                                          -(g["strongest_then"] or 0.0), -g["mean_alarm"]))

    def concepts(self, ordered: list) -> list:
        """Intention: each part a firing group shares with the taught figure, as a candidate concept of it, with the
        groups that show it."""
        found = {}
        for at, group in enumerate(ordered):
            if group["first_pictures"] is None:
                continue
            for shares in group["each_shares"].values():
                for key, value in shares.items():
                    found.setdefault(f"{key} {value}", set()).add(at + 1)
        return [{"concept": f"{self.truth.name}: {name}", "shown_by_groups": sorted(at)} for name, at in found.items()]

    def page(self) -> str:
        """Intention: the reading as a page a person can follow."""
        ordered = self.ordered()
        lines = [f"# False alarms of the {self.truth.name} network - grouped, broken down, in order", "",
                 f"Taught figure's make-up: {self.truth.values}", f"Rows read: {len(self.alarms.rows)}", "",
                 "| order | group | first fires at pictures | strongest then | mean alarm | each member shares with the "
                 "taught figure |", "|---|---|---|---|---|---|"]
        say = lambda shares: ", ".join(f"{k} {v}" for k, v in shares.items() if k != "curved") or "only being straight-edged" \
            if shares.get("curved") is False else (", ".join(f"{k} {v}" for k, v in shares.items()) or "nothing")
        for at, g in enumerate(ordered, 1):
            each = "; ".join(f"{m}: {say(s)}" for m, s in g["each_shares"].items())
            first = g["first_pictures"] if g["first_pictures"] is not None else "never"
            strong = f"{g['strongest_then']:.3f}" if g["strongest_then"] is not None else "-"
            lines.append(f"| {at} | {', '.join(g['members'])} | {first} | {strong} | {g['mean_alarm']:.3f} | {each} |")
        lines += ["", "## Each figure's make-up", ""]
        lines += [f"- {name}: {parts.values}" for name, parts in sorted(self.parts.items())]
        lines += ["", "## Candidate concepts of the taught figure, from what it is mistaken for", ""]
        lines += [f"- {c['concept']} (groups {c['shown_by_groups']})" for c in self.concepts(ordered)] or ["- none"]
        return "\n".join(lines) + "\n"


def read_rows(paths) -> list:
    """Intention: every kept row of the given files."""
    rows = []
    for path in paths:
        text = Path(path).read_text(encoding="utf-8")   # a row file, one JSON row a line
        rows += [json.loads(line) for line in text.splitlines() if line.strip()]
    return rows


if __name__ == "__main__":
    reading = AlarmOrder(read_rows(sys.argv[1:]), turns=360)   # fault: ok a turn a degree is enough to find the most common outline
    out = Path(__file__).resolve().parents[1] / "results" / "ALARM_ORDER.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(reading.page(), encoding="utf-8")
    print(reading.page())
