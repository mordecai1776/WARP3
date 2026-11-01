# WARP2/warp2/work/side/pass_evidence.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/pass_evidence.py
#  Used by   : warp2/work/side/true_image_lessons.py (whether a step of the
#              true-image well has passed, is going, or is set aside).
#  Uses      : stdlib math.
#  Description:
#    WHETHER A STEP HAS SHOWN IT PASSES — from every lesson of the step at
#    this size, not from a run. The old rule was PASS_STREAK lessons IN A
#    ROW with the corrected picture nearer the truth than what was shown.
#    Measured 2026-10-29 (progress.json): lens bending at its faintest
#    strength, full size, beat what was shown in 271 of its last 719 lessons
#    (38%) — ten in a row at that rate comes once in ~26,000 lessons, so the
#    step sat 2,000 lessons and the well never moved, while colour fringing
#    (0 of 54) and defocus (127 of 212) waited behind the front weight.
#    The same bar, as a gradient: ten beats in a row by chance is one in
#    2**PASS_STREAK; a step PASSES when its beats over all its lessons are
#    that unlikely by chance (the one-sided binomial tail at one half); it is
#    SET ASIDE when its beats are that unlikely to be AT LEAST chance — the
#    pair does not help at this step now, and more lessons will not show it —
#    so the well moves on (Andrew, 2026-10-29: "we need to not block it from
#    learning higher concepts just because it hasn't proven something ... it
#    shouldn't be a problem if we learn off of fake things and refine them
#    down later") and the step comes back after the kind's other steps
#    (the work queue's A/B hybrid, BUILD_LOG 911). Otherwise it is GOING.
#  User intention (Andrew, 2026-10-29): "figure out what's keeping it from
#    training, or why it's stalling." Project rules: nothing in chunks — a
#    gradient or exact maths; no limit but the design's own.
# ============================================================================
"""Has a step shown it passes — pass, set aside, or still going."""
from __future__ import annotations

import math

PASS, SET_ASIDE, GOING = "pass", "set aside", "going"


def tail_at_least(beats: int, lessons: int) -> float:
    """Intention: the chance of at least `beats` beats in `lessons` fair coin tosses (exact; log-space so a thousand
    lessons is no trouble)."""
    if lessons <= 0:
        return 1.0
    total = 0.0
    for k in range(int(beats), int(lessons) + 1):
        total += math.exp(math.lgamma(lessons + 1) - math.lgamma(k + 1) - math.lgamma(lessons - k + 1) - lessons * math.log(2.0))
    return min(1.0, total)


class PassEvidence:
    """Intention: the verdict on a step from its beats and lessons, against the bar a streak set."""

    def __init__(self, streak: int) -> None:
        """Intention: the streak the old rule asked for; the bar is one in 2**streak."""
        self.streak = int(streak)
        self.bar = 0.5 ** self.streak

    def verdict(self, beats: int, lessons: int) -> str:
        """Intention: PASS when beating this often is beyond chance at the bar; SET_ASIDE when beating this seldom is
        beyond chance (the pair does not help here now); GOING otherwise — and always GOING before `streak` lessons,
        so no step is judged on fewer lessons than the old rule needed."""
        beats, lessons = int(beats), int(lessons)
        if lessons < self.streak:
            return GOING
        if tail_at_least(beats, lessons) <= self.bar:
            return PASS
        if tail_at_least(lessons - beats, lessons) <= self.bar:
            return SET_ASIDE
        return GOING

    @staticmethod
    def counted(results: list, kind: str, strength: float, smaller_by: int, rung: int, since: float = 0.0) -> tuple:
        """Intention: (beats, lessons) of one step at one rung from the kept lesson rows — real pictures, lessons the
        concept itself learned, nothing-to-see rows left out (as the streak left them out), and only rows after
        `since` (when the step was last set aside and came back)."""
        beats = lessons = 0
        for row in results:
            if (row.get("kind") != kind or row.get("smaller_by") != smaller_by or int(row.get("rung", 0)) != int(rung)
                    or abs(float(row.get("strength", 0.0)) - float(strength)) > 1e-9):
                continue
            if row.get("nothing_to_see") or row.get("head") == "not real" or not row.get("learned", True):
                continue
            if float(row.get("at", 0.0) or 0.0) < since:
                continue
            lessons += 1
            if float(row.get("off_corrected", 0.0)) < float(row.get("off_shown", 0.0)):
                beats += 1
        return beats, lessons
