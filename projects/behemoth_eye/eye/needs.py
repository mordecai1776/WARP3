# WARP3/projects/behemoth_eye/eye/needs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/needs.py
#  Used by   : eye/eye.py.
#  Uses      : torch.
#  Description:
#    How the Eye notices it needs an action it does not have. Each time a
#    person, or the WARP, has to do something after the Eye has come to a
#    conclusion, that is written down: the master's answer, and what was done.
#    When the same thing keeps being done after answers that are more alike
#    than the Eye's answers usually are, and no action pair does it, the need
#    is proposed. A proposal is only a proposal: an action that touches the
#    world is made when a person says yes (authorised), and it is then taught
#    the answers it should have acted on.
#    What is kept is exact and does not grow with use: for each thing done,
#    the sum of the (unit-length) answers it followed and how many — the
#    mean likeness of those answers to each other follows exactly from that
#    sum — and the same for all answers together, with how much each new
#    answer's likeness to the usual direction varies (Welford's way). A new
#    action is taught on the usual answer each need followed.
#    2026-11-22: written only from what the WARP really did (warp_eye.py
#    answer_with_actions); a save without "done_only" came from labels and is
#    let go on restore.
#  User intention (Andrew, 2026-09-19):
#    "the production will be handled by a action pair. Which should be able
#    to be created and trained by need." Old families table: an action pair
#    is made when "a new authorised capability or repeated unmet action need
#    appears".
# ============================================================================
"""Unmet action needs, noticed from what others had to do."""
from __future__ import annotations

import math

import torch


def _unit(vector: torch.Tensor) -> torch.Tensor:
    """Intention: an answer's direction alone — likeness between answers is a cosine."""
    vector = vector.detach().float().reshape(-1)
    return vector / vector.norm().clamp(min=1e-12)


def _mean_likeness(total: torch.Tensor, count: int) -> float:
    """Intention: the mean cosine between every two of `count` unit answers whose sum is `total` — exact."""
    if count < 2:
        return 1.0
    return (float(total @ total) - count) / (count * (count - 1))


class Needs:
    """What was done from outside after the Eye's conclusions, kept as exact sums."""

    def __init__(self) -> None:
        """Intention: nothing recorded yet."""
        self.by_what: dict = {}
        self.total = None
        self.count = 0
        self.spread_n, self.spread_mean, self.spread_square = 0, 0.0, 0.0

    def record(self, master: torch.Tensor, what: str, by: str) -> None:
        """Intention: after this answer, `by` had to do `what` — the Eye did not."""
        unit = _unit(master)
        if self.total is not None and self.count:
            usual = self.total / self.count
            value = float(unit @ usual) / max(float(usual.norm()), 1e-12)
            self.spread_n += 1
            before = self.spread_mean
            self.spread_mean += (value - before) / self.spread_n
            self.spread_square += (value - before) * (value - self.spread_mean)
        self.total = unit.clone() if self.total is None else self.total + unit
        self.count += 1
        known = self.by_what.setdefault(str(what), {"sum": torch.zeros_like(unit), "count": 0,
                                                   "scale": 0.0, "by": []})
        known["sum"] = known["sum"] + unit
        known["count"] += 1
        known["scale"] += (float(master.detach().float().norm()) - known["scale"]) / known["count"]
        if str(by) not in known["by"]:
            known["by"].append(str(by))

    def _bar(self) -> float:
        """Intention: how alike answers usually are, plus how much that varies."""
        spread = math.sqrt(self.spread_square / self.spread_n) if self.spread_n > 1 else 0.0
        return _mean_likeness(self.total, self.count) + spread

    def proposals(self, have: set) -> list:
        """Needs that keep coming back and that no action pair meets.

        Intention: a need is proposed when the same `what` was done more than
        once and the answers it followed are more alike than all recorded
        answers usually are to each other — by more than that likeness varies.
        """
        if self.count < 2:
            return []
        bar = self._bar()
        out = []
        for what in sorted(set(self.by_what) - set(have)):
            known = self.by_what[what]
            if known["count"] < 2:
                continue
            together = _mean_likeness(known["sum"], known["count"])
            if together >= bar:
                out.append({"what": what, "times": known["count"], "alike": together,
                            "by": sorted(known["by"])})
        return out

    def answers_for(self, what: str) -> list:
        """Intention: the usual answer after which `what` was done (its mean direction at its usual size) — what a new action is taught on."""
        known = self.by_what.get(str(what))
        if not known or not known["count"]:
            return []
        direction = known["sum"] / known["count"]
        return [direction / direction.norm().clamp(min=1e-12) * known["scale"]]

    def met(self, what: str) -> None:
        """Intention: once an action meets a need, its record is let go so it is not proposed again."""
        self.by_what.pop(str(what), None)

    def kept(self) -> dict:
        """Intention: as plain data and tensors, for saving."""
        return {"by_what": {w: {"sum": k["sum"].clone(), "count": k["count"], "scale": k["scale"],
                                "by": list(k["by"])} for w, k in self.by_what.items()},
                "total": None if self.total is None else self.total.clone(), "count": self.count,
                "spread": [self.spread_n, self.spread_mean, self.spread_square], "done_only": True}

    def restore(self, kept) -> None:
        """Intention: back exactly as saved; an older save (every answer listed) is replayed into sums."""
        if isinstance(kept, list):
            for d in kept:
                self.record(d["master"], d["what"], d["by"])
            return
        # Intention (2026-11-22): a save made before "done_only" was written from examples' labels, never from what
        # anyone did (warp_eye.py's training loop wrote each label as a need), so none of it is a need; it is let go
        # and the record starts empty. Clean: old wrong data must not keep asking questions.
        if not kept.get("done_only"):
            return
        self.by_what = {w: {"sum": k["sum"], "count": int(k["count"]), "scale": float(k["scale"]),
                            "by": list(k["by"])} for w, k in kept["by_what"].items()}
        self.total, self.count = kept["total"], int(kept["count"])
        self.spread_n, self.spread_mean, self.spread_square = kept["spread"]
