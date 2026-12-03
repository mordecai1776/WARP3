# WARP3/warp2/train/worst_first.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/worst_first.py
#  Used by   : warp2/work/side/turns.py (which training step runs);
#              warp2/work/side/true_image_choice.py (which kind of error the
#              well teaches); warp2/train/tests/test_worst_first.py.
#  Uses      : warp2/train/front.py; (stdlib) dataclasses, math.
#  Description:
#    WORST TIMES FRONT. Of the things that could train now, the one that is
#    worst at its job, weighted by how near the front it is, goes first:
#        weight = error x front + waited / mean waited
#    - error: 0 good, 1 as bad as it gets. A thing never measured is as bad
#      as it gets (1): unproven is tried, never skipped.
#    - front: Front.weight — the first thing 1, the last 1/N.
#    - waited: seconds since it last trained, over the mean wait of the
#      things measured here; a thing never trained waits ONE MEAN LONGER
#      than the longest, so it wins its first turn and is measured from then
#      on (BUILD_LOG 2508 - "as long as the longest" tied it with whatever
#      had waited longest, and a step at the back of the front lost every
#      such tie, so three steps never ran at all). So everything keeps training: the longer a thing waits the
#      heavier it gets, and once it has waited longer than the pool's mean
#      it outweighs anything (error x front is never more than 1), so it
#      wins a turn; the weak basic things win most of the others. Added,
#      not multiplied: multiplied, a thing far back with a small error could
#      never catch a bad thing at the front (measured in the tests).
#    NOTHING IS A GATE. No pass is needed to be here and nothing is held
#    back for being unproven; the weight only says who goes next. Ties go to
#    the one nearer the front, then the order given.
#  User intention (Andrew, 2026-10-29): "It should constantly train
#    everything, but you're constantly trying to train the thing that was
#    worst in accordance with training the things that are closest to the
#    front." / "we need to not block it from learning higher concepts just
#    because it hasn't proven something. The fact that it hasn't proven
#    something shouldn't be a barrier".
# ============================================================================
"""Worst times front: who trains next, with nothing held back."""
from __future__ import annotations

import math
from dataclasses import dataclass

from warp2.train.front import Front


@dataclass(frozen=True)
class Candidate:
    """Intention: one thing that could train now — its name, how bad it is (None: never measured), and its wait."""

    name: str
    error: float | None = None
    waited: float = math.inf


class Waits:
    """Intention: each wait over the mean of the measured waits; never trained waits LONGER than the longest."""

    def of(self, candidates: list) -> dict:
        """Intention: each candidate's wait over the mean of the measured waits.

        Intention (BUILD_LOG 2508, measured 2026-12-01): A CANDIDATE NEVER TRAINED WAITS ONE MEAN LONGER THAN THE
        LONGEST MEASURED WAIT - not "as long as the longest", which is what this said before and what kept three
        steps from ever running at all. Giving it exactly the longest wait makes "never run" weigh the SAME as
        "ran a while ago", and then the only thing between them is error x front, which is at most 1 and is
        smallest for a step at the back of the front - so a step that has never run, which is always at the back
        (the front names it last), lost every tie to whatever had waited longest. Measured on the live machine:
        learn_the_dehydrated_form, write_notes_on_the_sources and infer_the_next_layer weighed 2.13, 2.10 and 2.08
        against learn_videos' 2.31, and had weighed something just under the top for days - never last, never
        first, never run. A thing never trained HAS waited longer than anything measured, so it weighs more. One
        mean more, because the mean is what the pool itself says a wait is worth; nothing here is a number anyone
        chose. It wins its first turn, and from that turn on it is measured like everything else.
        """
        finite = [c.waited for c in candidates if c.waited is not None and math.isfinite(c.waited)]
        if not finite:
            return {c.name: 1.0 for c in candidates}
        longest, mean = max(finite), sum(finite) / len(finite)
        never = longest + mean
        out = {}
        for c in candidates:
            waited = c.waited if (c.waited is not None and math.isfinite(c.waited)) else never
            out[c.name] = (waited / mean) if mean > 0.0 else 1.0
        return out


class WorstFirst:
    """Intention: the weights, and the pick — the heaviest, ties to the front."""

    def __init__(self, front: Front) -> None:
        """Intention: keep the front the ties are broken by."""
        self.front = front

    @staticmethod
    def error_of(candidate: Candidate) -> float:
        """Intention: a measured error clipped to 0..1; never measured is as bad as it gets."""
        if candidate.error is None:
            return 1.0
        try:
            error = float(candidate.error)
        except (TypeError, ValueError):
            return 1.0
        if math.isnan(error):
            return 1.0
        return max(0.0, min(1.0, error))

    def weights(self, candidates) -> dict:
        """Intention: name -> error x front + waited / mean waited, for every candidate in the front."""
        pool = [c for c in candidates if c.name in self.front]
        waits = Waits().of(pool)
        return {c.name: self.error_of(c) * self.front.weight(c.name) + waits[c.name] for c in pool}

    def pick(self, candidates) -> str | None:
        """Intention: the heaviest; ties to the one nearer the front, then the order given; None when nothing is here."""
        pool = [c for c in candidates if c.name in self.front]
        if not pool:
            return None
        weights = self.weights(pool)
        order = {c.name: i for i, c in enumerate(pool)}
        return max(pool, key=lambda c: (weights[c.name], -self.front.position(c.name), -order[c.name])).name

    def ordered(self, candidates) -> list:
        """Intention: every candidate in the front, heaviest first (the same tie rule as `pick`)."""
        pool = [c for c in candidates if c.name in self.front]
        weights = self.weights(pool)
        order = {c.name: i for i, c in enumerate(pool)}
        return [c.name for c in sorted(pool, key=lambda c: (-weights[c.name], self.front.position(c.name), order[c.name]))]
