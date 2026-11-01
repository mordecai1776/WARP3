# WARP2/warp2/refine/value.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/value.py
#  Used by   : warp2/refine/refinery.py.
#  Uses      : warp2/refine/proxy.py, warp2/refine/rows.py; stdlib hashlib,
#              math, random, statistics.
#  Description:
#    What each group of rows is worth: how much worse the fresh learner does on
#    held-out rows when that group is left out. Measured against NOISE — the
#    same measure on random groups of the same sizes, which should be worth
#    nothing — so a group is said to help, to harm, or to make no difference
#    only when it stands out from what chance alone does.
#  User intention (Andrew, 2026-09-23): refine "down to the most useful", and
#    "get rid of the parts of them that just don't make a difference or train
#    in the wrong way". Group influence by leaving it out is the idea behind
#    datamodels and TracIn/TRAK (arXiv 2002.08484, 2303.14186), done exactly
#    here because the learner is small.
# ============================================================================
from __future__ import annotations

import hashlib
import random
import statistics

from warp2.refine.rows import text_of

# Intention: the usual 95% confidence (z = 1.96), the same "sure" the
# proven-size reading uses (warp2/parts/reliable_size.py).
Z = 1.96


def held_out(row: dict) -> bool:
    """Intention: one row in five, by a hash of its id — never trained on, the same split every time."""
    return int(hashlib.sha256(row["id"].encode("utf-8")).hexdigest()[:8], 16) % 5 == 0


class GroupValue:
    """Each group's worth, and whether it stands out from chance."""

    def __init__(self, learner, z: float = Z) -> None:
        """Intention: keep the learner used to weigh groups and how far from chance a group must be."""
        self.learner = learner
        self.z = float(z)

    def weigh(self, groups: dict) -> dict:
        """{"base", "noise", "groups": {key: {"rows", "value", "verdict"}}} over the held-out rows."""
        train = {key: [r for r in rows if not held_out(r)] for key, rows in groups.items()}
        test = [text_of(r) for rows in groups.values() for r in rows if held_out(r)]
        flat = [r for rows in train.values() for r in rows]
        if not test or not flat:
            return {"base": 0.0, "noise": 0.0, "groups": {}, "held_out": len(test)}
        whole = self.learner.fit([text_of(r) for r in flat])
        base = self.learner.score(whole, test)

        def worth(rows) -> float:
            """Intention: how much worse the held-out score gets when these rows are left out of the pool."""
            part = self.learner.fit([text_of(r) for r in rows])
            return base - self.learner.score(whole.minus(part), test)

        values = {key: worth(rows) for key, rows in train.items() if rows}
        noise = self.noise(flat, [len(rows) for rows in train.values() if rows], worth)
        out = {}
        for key, value in values.items():
            verdict = ("helps" if value > self.z * noise else
                       "harms" if value < -self.z * noise else "no_difference")
            out[key] = {"rows": len(train[key]), "value": round(value, 6), "verdict": verdict}
        return {"base": round(base, 6), "noise": round(noise, 6), "groups": out, "held_out": len(test)}

    @staticmethod
    def noise(flat: list, sizes: list, worth) -> float:
        """How much a group of random rows is 'worth' — the spread chance alone gives.

        Intention: PLACEBO GROUPS, the same sizes as the real ones, drawn with a
        fixed seed so two runs on the same pool agree. Their values should be
        nothing; their spread is what a real group must beat.
        """
        shuffled = list(flat)
        random.Random(len(flat)).shuffle(shuffled)
        values, at = [], 0
        for size in sizes:
            if at + size > len(shuffled):
                at = 0
            values.append(worth(shuffled[at:at + size]))
            at += size
        return statistics.pstdev(values) if len(values) > 1 else abs(values[0]) if values else 0.0
