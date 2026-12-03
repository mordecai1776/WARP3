# WARP3/projects/behemoth_eye/eye/pace.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/pace.py
#  Used by   : eye/warp_eye.py (WarpEye.train_pending).
#  Uses      : (stdlib) math.
#  Description:
#    How fast a part of the WARP's Eye learns, measured: how much of its set
#    it got more right, per second of training. Kept with the part, so the
#    next turn can spend its time where the learning is.
#      * Pace — the record: rounds, the mean gain a second and its spread
#        (Welford), and the mean seconds one example costs.
#      * due() — worth() or rested long enough: a part not worth more time
#        rests 1, 2, 4, ... turns while it stays flat, and is always tried
#        again (2026-10-09, fix 4.8).
#      * worth() — whether more time here is certainly worth it: the mean
#        less one standard error is above nothing. A part measured fewer
#        than twice is unmeasured and is always tried, so nothing is shut
#        out before it has been seen.
#      * first() — what to sort by: the mean plus one standard error, so a
#        part that might be the best is put first while it is still unsure.
#      * portion() — how many of its examples fit the time it has. An
#        unmeasured part takes the square root of its set: a small set whole,
#        a big set tasted, and the measurement decides the rest.
#  User intention (Andrew, 2026-09-20):
#    "Then the training was worth it in most cases we just need to have it go
#    on for less time." So time is not cut by a number — it is given to the
#    parts that are measurably learning, and the rest wait.
# ============================================================================
"""How fast a part learns, per second, measured."""
from __future__ import annotations

import math


class Pace:
    """One part's measured gain a second.

    Intention: the smallest thing that can answer "is more time here worth
    it, and how much of the set fits in the time there is".
    """

    def __init__(self, rounds: int = 0, mean: float = 0.0, square: float = 0.0,
                 each: float = 0.0, rest: int = 0, waited: int = 0) -> None:
        """Intention: Welford's running mean and sum of squares, the cost of one example, and its rest."""
        self.rounds = int(rounds)
        self.mean = float(mean)
        self.square = float(square)
        self.each = float(each)
        # Intention (2026-10-09, fix 4.8, check C3): how many turns a part not
        # worth more time rests before it is tried again, and how many it has
        # rested. A part shut out was never measured again, so it could never
        # show it had started learning.
        self.rest = int(rest)
        self.waited = int(waited)
        # Intention (2026-11-08): how many parts the turns are shared among - the most this part waits (due).
        self.among = 0

    @classmethod
    def of(cls, known: dict, among: int = 0) -> "Pace":
        """Intention: the pace kept with a part, or an unmeasured one; `among` is how many parts share the turns."""
        kept = (known or {}).get("pace") or {}
        pace = cls(kept.get("rounds", 0), kept.get("mean", 0.0),
                   kept.get("square", 0.0), kept.get("each", 0.0),
                   kept.get("rest", 0), kept.get("waited", 0))
        pace.among = int(among)
        return pace

    def into(self, known: dict) -> None:
        """Intention: kept with the part, so it is saved and read back with parts.json."""
        known["pace"] = {"rounds": self.rounds, "mean": self.mean,
                         "square": self.square, "each": self.each,
                         "rest": self.rest, "waited": self.waited}

    def add(self, gain: float, seconds: float, examples: int) -> None:
        """One round: how much more of the set it got right, and what it cost."""
        seconds = max(float(seconds), 1e-6)
        rate = float(gain) / seconds
        self.rounds += 1
        step = rate - self.mean
        self.mean += step / self.rounds
        self.square += step * (rate - self.mean)
        cost = seconds / max(int(examples), 1)
        # Intention: the cost of an example is a running mean too, so one
        # slow round does not decide the next one on its own.
        self.each = cost if self.rounds < 2 else self.each + (cost - self.each) / self.rounds
        # Intention (2026-10-09, fix 4.8): still not worth it, it rests twice as
        # long as last time before the next try; worth it, it rests not at all.
        self.rest = 0 if self.worth() else max(1, 2 * self.rest)
        self.waited = 0

    def due(self, among: int | None = None) -> bool:
        """Whether the part is trained this turn: worth the time, or rested long enough to be measured again.

        Intention (Andrew, 2026-11-08 14:55: train more on what improves AND more on what improves
        less; research: learning-progress schedules keep a floor of even turns - Aioli 2024 found
        most mixers lose to equal shares without one): however long a part's rest has doubled to,
        it waits no more turns than there are parts (`among`), so every part is measured again at
        least as often as an even share would give it. Measured live 2026-11-08: rests had doubled
        to 2^56 turns - never again.
        """
        among = self.among if among is None else among
        return self.worth() or self.waited >= self.rest or (among > 0 and self.waited >= among)

    def wait(self) -> None:
        """Intention: one turn rested."""
        self.waited += 1

    def error(self) -> float:
        """Intention: one standard error of the mean gain a second."""
        if self.rounds < 2:
            return 0.0
        return math.sqrt(self.square / (self.rounds - 1)) / math.sqrt(self.rounds)

    def worth(self) -> bool:
        """Whether more time here is certainly worth something.

        Intention: measured fewer than twice, there is no bound and it is
        tried. Measured, it must be above nothing by more than its own
        standard error — a choice at a known point of certainty, not a guess
        that this part is done.
        """
        if self.rounds < 2:
            return True
        return self.mean - self.error() > 0.0

    def first(self) -> float:
        """Intention: what to sort by — the highest it could be, so the unsure are not left behind."""
        if self.rounds < 1:
            return float("inf")
        return self.mean + self.error()

    def portion(self, count: int, left: float) -> int:
        """How many of `count` examples fit in `left` seconds.

        Intention: unmeasured, the square root of the set — a small set is
        taken whole and a big one is tasted, so the first round measures
        instead of spending an afternoon. Measured, it is the time there is
        divided by what one example costs. Never fewer than two, which is
        what a set needs to be trained at all.
        """
        count = int(count)
        if self.rounds < 1 or self.each <= 0.0:
            return max(2, min(count, int(math.sqrt(count)) or count))
        if left <= 0.0:
            return 2
        return max(2, min(count, int(left / self.each)))
