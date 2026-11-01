# WARP2/projects/behemoth_eye/eye/made.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/made.py
#  Used by   : eye/eye.py (Eye.train_held), eye/warp_eye.py
#              (WarpEye.train_pending).
#  Uses      : (stdlib) math.
#  Description:
#    How much made data (variations, void, near misses) is worth making per
#    real example — measured, not set.
#      * Made — what each amount on the ladder (0, 1, 2, 4, 8) has bought:
#        the mean gain a second and its spread (Welford).
#      * next() — the amount to use now: an amount never tried while an
#        untried one could still beat the best (its high bound is above the
#        best low bound), otherwise the one that is certainly best. A tie
#        goes to the smaller amount, because it costs less.
#      * best() — the amount and what is known about it, for the record.
#    A record seen fewer than twice has no bound and is not yet a measure.
#  User intention (Andrew, 2026-09-20): "is the synthetic training helpfull"
#    — the honest answer was that nothing had ever measured what the made
#    data buys, so it is measured here, and the map's own way of choosing
#    (try, measure, keep what is certainly better) decides the amount.
# ============================================================================
"""How much made data is worth making, measured."""
from __future__ import annotations

import math

# Intention: the same doubling ladder the tensegrity weights use — enough
# spread to find the shape of the curve with few trials. 0 is on it because
# "none" is an answer.
LADDER = (0, 1, 2, 4, 8)


class Made:
    """What each amount of made data has bought, and which to use now."""

    def __init__(self, rows: dict | None = None) -> None:
        """Intention: a row per amount tried — rounds, mean gain a second, sum of squares."""
        self.rows = {str(k): dict(v) for k, v in (rows or {}).items()}

    @classmethod
    def of(cls, known: dict) -> "Made":
        """Intention: the record kept with a part or a holder, or an empty one."""
        return cls((known or {}).get("made"))

    def into(self, known: dict) -> None:
        """Intention: kept with the part, so it is saved and read back."""
        known["made"] = self.rows

    def add(self, amount: int, gain: float, seconds: float) -> None:
        """One round at `amount`: how much more of the set it got right, per second."""
        row = self.rows.setdefault(str(int(amount)), {"rounds": 0, "mean": 0.0, "square": 0.0})
        rate = float(gain) / max(float(seconds), 1e-6)
        row["rounds"] += 1
        step = rate - row["mean"]
        row["mean"] += step / row["rounds"]
        row["square"] += step * (rate - row["mean"])

    def _bounds(self, amount: int) -> tuple:
        """Intention: mean, less and plus one standard error; unbounded under two rounds."""
        row = self.rows.get(str(int(amount)))
        if not row or int(row["rounds"]) < 2:
            return (0.0, float("-inf"), float("inf"))
        rounds = int(row["rounds"])
        error = math.sqrt(float(row["square"]) / (rounds - 1)) / math.sqrt(rounds)
        return (float(row["mean"]), float(row["mean"]) - error, float(row["mean"]) + error)

    def next(self, fallback: int = 1) -> int:
        """The amount to make per example now.

        Intention: an untried amount is tried first, so the curve is seen
        before it is trusted. Then, while any amount could still beat the
        best (its high bound is above the best's low bound), the contenders
        take turns — fewest rounds first. When one is certainly best, it is
        used. `fallback` is what to use when the ladder holds nothing.
        """
        untried = [a for a in LADDER if str(a) not in self.rows]
        if untried:
            return int(fallback) if int(fallback) in untried else untried[0]
        best = max(LADDER, key=lambda a: self._bounds(a)[0])
        low = self._bounds(best)[1]
        running = [a for a in LADDER if a != best and self._bounds(a)[2] >= low]
        if running:
            return min(running, key=lambda a: (int(self.rows[str(a)]["rounds"]), a))
        return int(best)

    def best(self) -> dict:
        """Intention: what the record says now — the amount, its mean and whether it is settled."""
        if not self.rows:
            return {"amount": None, "mean": 0.0, "settled": False}
        best = max(LADDER, key=lambda a: self._bounds(a)[0])
        mean, low, _ = self._bounds(best)
        settled = all(self._bounds(a)[2] < low for a in LADDER if a != best)
        return {"amount": int(best), "mean": mean, "settled": bool(settled)}
