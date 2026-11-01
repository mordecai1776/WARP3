# WARP2/projects/behemoth_eye/eye/tensegrity/level.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tensegrity/level.py
#  Used by   : tensegrity/trainer.py (plan), tensegrity/field_map.py
#              (response); eye/tests.
#  Uses      : torch.
#  Description:
#    Level training from the map. For each unit, what training it any
#    number of times does to every example is known at the counts measured
#    (and nothing at zero). Between two measured counts the field is known,
#    so a part-count there is read by straight-line interpolation; beyond
#    the last measured count nothing is known, so no weight goes there. A
#    plan gives each unit a weight. Its predicted losses come from the map
#    (field_map.py): the units' changes added together, corrected by what
#    real trials showed training together does. The plan starts from the
#    level move — every unit together, each kind brought to one level, at
#    every amount the map knows — and is then refined one unit at a time,
#    over and over, trying every whole count measured and a
#    part-count halfway between neighbours, keeping any change that brings
#    the predicted score closer to the goal (objective.py), until none does.
#  User intention (Andrew, 2026-09-19): "use that data to try to do level
#    training on all examples" — "it will only do partials when a field is
#    known to just give a mathematical clarity to a desired point of
#    resolution of the situation."
# ============================================================================
"""Planning weights from the map."""
from __future__ import annotations

import torch


def response(field: dict, weight: float) -> torch.Tensor:
    """Intention: one unit's change on every example at a weight, read from its measured counts (0 at 0, straight lines between)."""
    counts = sorted(field)
    zero = torch.zeros_like(field[counts[0]])
    if weight <= 0.0:
        return zero
    below, below_row = 0.0, zero
    for c in counts:
        if weight <= c:
            share = (weight - below) / (c - below)
            return below_row + share * (field[c] - below_row)
        below, below_row = float(c), field[c]
    return field[counts[-1]]


def candidates(field: dict) -> list:
    """Intention: every measured count, and the halfway part-count between neighbours — only where the field is known."""
    counts = [0.0] + sorted(float(c) for c in field)
    halves = [(a + b) / 2.0 for a, b in zip(counts, counts[1:])]
    return sorted(set(counts + halves))


def balance(unit_kinds: list) -> list:
    """Intention: each unit's share when every kind is trained to one level — a kind with few units gets as much training in all as a kind with many."""
    counts = {k: unit_kinds.count(k) for k in set(unit_kinds)}
    return [len(unit_kinds) / (len(counts) * counts[k]) for k in unit_kinds]


def plan(start: torch.Tensor, units: list, fields: list, predict, value, unit_kinds: list = None) -> tuple:
    """A weight for every unit, the losses the map predicts for it, and its score.

    Intention: `predict(units, weights)` is the map's predicted change on
    the set; `value(losses)` is the score to bring down (objective.score).
    First the level move: every unit together, each kind brought to one
    level (`balance`), at every amount the map knows — training all of them
    at once is what one unit at a time cannot find when helping one kind
    alone pushes another over the line (measured 2026-09-19: from a fresh
    synthetic pair, every single example's training alone made the set
    worse, so a one-at-a-time search never left zero). Then passes over
    the units, one at a time, while any change moves the score closer.
    """
    weights = [0.0] * len(units)
    best = value(start + predict(units, weights))
    if unit_kinds:
        share = balance(list(unit_kinds))
        amounts = sorted({a for f in fields for a in candidates(f) if a > 0})
        for amount in amounts:
            trial = [amount * b for b in share]
            got = value(start + predict(units, trial))
            if got < best:
                best, weights = got, trial
    improved = True
    while improved:
        improved = False
        for u, field in enumerate(fields):
            for w in candidates(field):
                if w == weights[u]:
                    continue
                trial = list(weights)
                trial[u] = w
                got = value(start + predict(units, trial))
                if got < best:
                    best, weights = got, trial
                    improved = True
    return weights, start + predict(units, weights), best
