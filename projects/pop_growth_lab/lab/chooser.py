# WARP3/projects/pop_growth_lab/lab/chooser.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/chooser.py
#  Used by   : lab/path_run.py (taught after a search; its path walked beside the search's), tests.
#  Uses      : lab/paths.py (CHOICES, State, step_from, best_of); torch; stdlib json.
#  Description:
#    A CHOOSER THAT LEARNS WHICH MOVE TO MAKE. The search tries every move from every state and writes down what
#    the state looked like and what each move gained (results/choices.jsonl). From those lines a small chooser is
#    fitted: for each move, a straight-line reading from the state's features to the gain in right answers that
#    move gave (an exact least-squares fit, the features set against their own mean and spread), less a charge
#    for each node the move added. To choose, it reads the state and takes the move it expects most from. A path
#    walked by the chooser makes one move a step - no trying of every move - so it costs a small part of a search.
#    This is the lab's stand-in for what the master would do in the Eye: choose the move from the state.
#  User intention (Andrew, 2026-11-27 15:13: "do them all" - learn the choice).
# ============================================================================
"""Fit, from what the search saw, which move helps in which state; then walk a path one chosen move at a time."""
from __future__ import annotations

import json

import torch

from .paths import CHOICES, State, step_from


class Chooser:
    """Intention: one straight-line reading a move, from a state's features to the gain that move gave."""

    def __init__(self) -> None:
        """Intention: nothing learned yet."""
        self.lines, self.mean, self.spread, self.node_cost = {}, None, None, 0.0

    def fit(self, rows: list) -> "Chooser":
        """Intention: learn from the search's lines - only moves that were made; a move seen fewer times than it
        has features to read is left out (a line through too few points says nothing)."""
        made = [r for r in rows if r.get("made") and r.get("gain") is not None]
        # Andrew 2026-11-27 17:31 (more right with less): where the lines say what a move cost, the chooser learns
        # the gain FOR THAT WORK (gain / work), not the bare gain - older lines that do not say it are left out then
        costed = [r for r in made if (r.get("work") or 0) > 0]
        if costed:
            scale = sum(r["work"] for r in costed) / len(costed)          # so the numbers stay near a gain's own size
            made = [{**r, "gain": r["gain"] / r["work"] * scale} for r in costed]
        if not made:
            return self
        every = torch.tensor([r["features"] for r in made], dtype=torch.float64)
        self.mean, spread = every.mean(0), every.std(0)
        self.spread = torch.where(spread > 0, spread, torch.ones_like(spread))
        # what a node costs: the mean gain a node-adding move gave for each node it added - a move must beat that
        added = [(r["gain"], r["nodes"]) for r in made if (r.get("nodes") or 0) > 0]
        self.node_cost = max(0.0, sum(g for g, _n in added) / sum(n for _g, n in added)) if added else 0.0
        for move in sorted({r["move"] for r in made}):
            mine = [r for r in made if r["move"] == move]
            if len(mine) <= every.shape[1]:
                continue
            x = (torch.tensor([r["features"] for r in mine], dtype=torch.float64) - self.mean) / self.spread
            x = torch.cat([x, torch.ones(len(mine), 1, dtype=torch.float64)], dim=1)
            y = torch.tensor([[r["gain"] - self.node_cost * max(0, r.get("nodes") or 0)] for r in mine], dtype=torch.float64)
            # the smallest line that fits: when two features move together (they do early in a search) many lines
            # fit the same points, and the plain solver gave a different one from run to run; this one is always the same
            self.lines[move] = (torch.linalg.pinv(x) @ y).squeeze(1)
        return self

    def expects(self, features: list) -> dict:
        """Intention: what each move it knows is expected to gain from a state that looks like this."""
        if self.mean is None:
            return {}
        x = (torch.tensor(features, dtype=torch.float64) - self.mean) / self.spread
        x = torch.cat([x, torch.ones(1, dtype=torch.float64)])
        return {move: float(line @ x) for move, line in self.lines.items()}

    def pick(self, features: list) -> str | None:
        """Intention: the move expected to gain most; None when it knows no move."""
        got = self.expects(features)
        return max(got, key=got.get) if got else None


def read_choices() -> list:
    """Intention: every line the searches wrote down."""
    if not CHOICES.is_file():
        return []
    rows = []
    for line in CHOICES.read_text(encoding="utf-8").splitlines():  # fault: ok the lab's own append-only notes, read as written
        try:
            rows.append(json.loads(line))
        except ValueError:  # fault: ok a line cut short by a stopped run is passed over
            continue
    return rows


def walk(chooser: Chooser, start: State, task, seed: int, stretch: int, steps: int, moves: dict) -> State:
    """Intention: a path made one chosen move at a time; when the chosen move cannot be made the next best is tried."""
    state = start
    for _ in range(steps):
        expected = chooser.expects(state.features())
        for move in sorted(expected, key=expected.get, reverse=True):
            got = step_from(state, move, moves[move], task, seed, stretch) if move in moves else None
            if got is not None:
                state = got
                break
        else:
            break
    return state
