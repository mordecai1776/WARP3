# WARP2/projects/behemoth_eye/eye/tensegrity/field_map.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tensegrity/field_map.py
#  Used by   : tensegrity/trainer.py, tensegrity/__init__.py; eye/tests.
#  Uses      : tensegrity/level.py (response), tensegrity/objective.py;
#              torch; (stdlib) math.
#  Description:
#    The map of what each training does to the whole. It holds:
#      * every measured unit (one example, or a group trained together):
#        at each count, how the loss of every example of the set changed,
#        and how every watched example changed — examples never trained
#        on (the concept's held-back pieces), so the map also shows what a
#        training does beyond what it was taught;
#      * every plan that was tried for real: its weight on each example,
#        what the map predicted, and what actually happened.
#    A prediction adds each unit's measured change together. Training
#    several examples at once is not the sum of training each alone, so
#    every real trial also measures that difference (its residual), and the
#    map corrects later predictions by it, smoothly: near a tried plan the
#    correction is what was measured there, fading with distance in weight
#    space (a Gaussian whose width is the usual spacing of the tried plans).
#    The more is tried, the better the map knows the whole field.
#    Every training is done fresh from the checkpoint and its changes are
#    recorded as measured: that record is the map (`analysis` gives it back
#    whole as "measured" and "tried"). `analysis` also reads it as knowledge: what each example's
#    training does to its own loss, to each kind, to the watched examples,
#    how its effect grows with more trains, who it helps and who it hurts,
#    and how far training together differs from training alone.
#  User intention (Andrew, 2026-09-19): "the point was to have a analysis
#    done on the results and how they affect the model ... You need to map
#    how things change and use that to see what each training does the the
#    whole that is the entire point."
# ============================================================================
"""The map of how training each unit changes the whole."""
from __future__ import annotations

import math

import torch

from .level import response
from .objective import right, score


def expanded(units: list, weights: list, n: int) -> torch.Tensor:
    """Intention: a plan as one weight per example — so plans made of different units can be compared and placed in one weight space.

    Intention (BUILD_LOG 1431, measured: 0.9 s of a 10 s round was this loop): the places are written in one go when
    no example is in two units; when one is, in order, so the later unit's weight is the one kept, as before.
    """
    out = torch.zeros(int(n))
    places, values = [], []
    for unit, w in zip(units, weights):
        for i in unit:
            places.append(int(i))
            values.append(float(w))
    if len(set(places)) == len(places):
        if places:
            out[torch.tensor(places, dtype=torch.long)] = torch.tensor(values, dtype=out.dtype)
        return out
    for i, w in zip(places, values):
        out[i] = w
    return out


class InfluenceMap:
    """Measured units and real trials, from one checkpoint."""

    def __init__(self, start: torch.Tensor, watched_start: torch.Tensor, kinds: torch.Tensor,
                 watched_kinds: torch.Tensor, point: float) -> None:
        """Intention: the set and the watched examples as they were at the checkpoint."""
        self.start, self.watched_start = start, watched_start
        self.kinds, self.watched_kinds, self.point = kinds, watched_kinds, float(point)
        self.units: dict = {}
        self.trials: list = []
        self._known = None
        # Intention (BUILD_LOG 1431): a unit's change at a weight read once and kept - planning asks for the same
        # (unit, weight) thousands of times in a round; a new measurement of the unit clears what was kept for it.
        self._responses: dict = {}

    # -- what was measured ---------------------------------------------------

    def record_unit(self, unit: list, count: int, change: torch.Tensor, watched: torch.Tensor) -> None:
        """Intention: one unit trained `count` times from the checkpoint: its change on the set and on the watched examples."""
        key = tuple(int(i) for i in unit)
        known = self.units.setdefault(key, {"set": {}, "watched": {}})
        known["set"][float(count)], known["watched"][float(count)] = change, watched
        self._responses = {k: v for k, v in self._responses.items() if k[0] != key}

    def field(self, unit: list) -> dict:
        """Intention: a unit's measured changes on the set, by count."""
        return self.units[tuple(int(i) for i in unit)]["set"]

    def record_trial(self, by: str, units: list, weights: list, actual: torch.Tensor,
                     watched: torch.Tensor) -> dict:
        """One plan tried for real: what the map said before, what happened, and how wrong the sum was.

        Intention: `additive` is the plain sum of the units' measured
        changes; `predicted` adds the correction from earlier trials; the
        residual (actual minus the sum) is what training together did that
        training alone did not, and it corrects every later prediction.
        """
        w = expanded(units, weights, self.start.numel())
        additive = self.additive(units, weights)
        predicted = additive + self.correction(w)
        trial = {"by": str(by), "units": [list(u) for u in units], "weights": [float(x) for x in weights],
                 "vector": w, "additive": additive, "predicted": predicted, "actual": actual,
                 "watched": watched, "residual": actual - additive}
        self.trials.append(trial)
        self._known = None
        return trial

    # -- predicting ----------------------------------------------------------

    def additive(self, units: list, weights: list) -> torch.Tensor:
        """Intention: every unit's measured change at its weight, added together (straight lines between measured counts)."""
        total = torch.zeros_like(self.start)
        for unit, w in zip(units, weights):
            if w > 0.0:
                total = total + self._response(unit, float(w))
        return total

    def _response(self, unit: list, weight: float) -> torch.Tensor:
        """Intention: `response` for this unit at this weight, read once per measurement of the unit (the same tensor every time)."""
        key = (tuple(int(i) for i in unit), weight)
        if key not in self._responses:
            self._responses[key] = response(self.field(unit), weight)
        return self._responses[key]

    def _tried(self) -> tuple:
        """The tried plans as one table, their residuals, and their usual spacing — worked out once per new trial.

        Intention: the spacing is the median distance between tried plans
        and the checkpoint, so the correction reaches as far as trials are
        usually apart.
        """
        if self._known is None:
            points = torch.stack([torch.zeros_like(self.start)] + [t["vector"] for t in self.trials])
            gaps = torch.pdist(points) if points.size(0) > 1 else torch.empty(0)
            gaps = gaps[gaps > 0]
            width = float(gaps.median()) if gaps.numel() else 1.0
            self._known = (points[1:], torch.stack([t["residual"] for t in self.trials]), width)
        return self._known

    def correction(self, w: torch.Tensor) -> torch.Tensor:
        """What training together has been measured to add near this plan.

        Intention: at a tried plan, exactly its residual; between tried
        plans, a smooth blend; far from all of them, fading to nothing (the
        sum of the near ones' closeness never counts for less than one).
        """
        if not self.trials:
            return torch.zeros_like(self.start)
        vectors, residuals, width = self._tried()
        close = torch.exp(-0.5 * ((vectors - w).norm(dim=1) / width) ** 2)
        return (close[:, None] * residuals).sum(dim=0) / max(float(close.sum()), 1.0)

    def predicted(self, units: list, weights: list) -> torch.Tensor:
        """Intention: the map's best prediction of the set's change for a plan — the sum, corrected by what trials showed."""
        return self.additive(units, weights) + self.correction(expanded(units, weights, self.start.numel()))

    def tried(self, units: list, weights: list) -> bool:
        """Intention: whether this exact plan (as weights on examples) was already tried for real."""
        w = expanded(units, weights, self.start.numel())
        return any(torch.allclose(w, t["vector"]) for t in self.trials)

    # -- reading it back as knowledge -----------------------------------------

    def analysis(self) -> dict:
        """What the map knows, in numbers a person or a later round can read.

        Intention: for each example trained alone — at the count where it
        did the most good for the set — its change on itself, on each kind,
        on the watched examples, how many it helps and hurts, and how its
        effect grows with more trains (the size of the change at each count
        over the size at the smallest amount measured, per train: 1 grows in
        proportion, below 1 levels off, a sign flip reverses). For each
        trial, how far the plain sum missed (how much training together
        differs from training alone) and how far the corrected map missed.
        """
        kinds = [int(k) for k in self.kinds]
        examples = []
        for unit, known in sorted(self.units.items()):
            if len(unit) != 1:
                continue
            i = unit[0]
            fields = known["set"]
            best = min(fields, key=lambda c: score(self.start + fields[c], self.kinds, self.point))
            change = fields[best]
            one = fields[min(fields)]
            growth = {float(c): float((fields[c] * one).sum() / max(float((one * one).sum()), 1e-24))
                      * min(fields) / c for c in sorted(fields)}
            watched = known["watched"][best]
            examples.append({
                "example": i, "kind": kinds[i], "best_trains": float(best),
                "own": float(change[i]),
                "on_others": float(change.sum() - change[i]),
                "on_kinds": {int(k): float(change[self.kinds == k].mean()) for k in torch.unique(self.kinds)},
                "helps": int((change < 0).sum() - (1 if float(change[i]) < 0 else 0)),
                "hurts": int((change > 0).sum() - (1 if float(change[i]) > 0 else 0)),
                "on_watched": float(watched.mean()) if watched.numel() else None,
                "growth": growth})
        trials = []
        for t in self.trials:
            size = max(float(t["actual"].norm()), 1e-12)
            after = self.start + t["actual"]
            trials.append({
                "by": t["by"], "score": list(score(after, self.kinds, self.point)),
                "right": right(after, self.kinds, self.point),
                "together_differs": float(t["residual"].norm()) / size,
                "map_missed": float((t["actual"] - t["predicted"]).norm()) / size,
                "on_watched": float(t["watched"].mean()) if t["watched"].numel() else None})
        # Intention: the map itself — what each amount of training did,
        # each trained fresh from the checkpoint and recorded as measured
        # (Andrew: "What each amount does should be what is there").
        measured = [{"unit": list(unit),
                     "set": {float(c): [float(v) for v in ch] for c, ch in sorted(known["set"].items())},
                     "watched": {float(c): [float(v) for v in ch] for c, ch in sorted(known["watched"].items())}}
                    for unit, known in sorted(self.units.items())]
        tried = [{"by": t["by"], "weights": [float(v) for v in t["vector"]],
                  "set": [float(v) for v in t["actual"]], "watched": [float(v) for v in t["watched"]]}
                 for t in self.trials]
        return {"measured": measured, "tried": tried, "examples": examples, "trials": trials,
                "together_differs": (sum(t["together_differs"] for t in trials) / len(trials)) if trials else None}
