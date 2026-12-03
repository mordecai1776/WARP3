# WARP3/projects/behemoth_eye/eye/errors/nothing_to_see.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/nothing_to_see.py
#  Used by   : warp2/work/side/true_image_lessons.py (whether a lesson counts
#              toward the pass streak), eye/errors/tests/test_nothing_to_see.py.
#  Uses      : nothing outside the standard library.
#  Description:
#    Says when a lesson's error barely changed its picture — "nothing to see"
#    — measured against the step's OWN recent lessons, not a fixed number (a
#    temperature, not a bar): the lesson's distance from the truth as shown
#    (`off_shown`) is in the lowest quarter of the same step's last lessons
#    (same kind, strength, shrink and size). Such a lesson is still taught and
#    kept; it only neither adds to nor breaks the pass streak, the same as the
#    picture head leaving what it cannot see unknown.
#    Found (BUILD_LOG 835 plan, checked again 2026-10-28): at lens bending
#    +0.1, half size, 980 lessons, the quarter where the bend showed least
#    were helped 18% of the time, the rest 76%; with those counted the best
#    streak was 9 of the 10 needed, and the step sat there for hours.
#  User intention (Andrew, 2026-10-28 03:16): "Let's do 1 and get a broader
#    dataset on it and look for one online that was meant for it and then look
#    into wiring the dataset generation system to this part of the eye";
#    (2026-10-27 23:09) "we need to leave some parts unknown so we dont have it
#    feed weird answers at times". Plan: design/plans/
#    DATASETS_FOR_THE_HEAD_AND_CONCEPTS.md step 2. BUILD_LOG 845.
# ============================================================================
"""Whether a lesson's error barely showed in its picture, against the step's own recent lessons."""
from __future__ import annotations

# Intention: how many of the step's own last lessons the quarter mark is read from.
RECENT = 200
# Intention: the fewest earlier lessons of the step before anything is called "nothing to see";
# before that every lesson counts, as it always did.
FEWEST = 20
# Intention: the share of the step's lessons, lowest change first, called "nothing to see".
QUARTER = 0.25


class NothingToSee:
    """Intention: one question — did this lesson's error barely change its picture, for this step?"""

    @staticmethod
    def same_step(row: dict, said: dict) -> bool:
        """Intention: a kept row from the same step and size as this lesson, taught as a lesson (not a recheck)."""
        return (row.get("why") == "lesson" and row.get("kind") == said.get("kind")
                and row.get("strength") == said.get("strength") and row.get("smaller_by") == said.get("smaller_by")
                and row.get("rung") == said.get("rung") and isinstance(row.get("off_shown"), (int, float)))

    def mark(self, results: list, said: dict):
        """Intention: the quarter mark of `off_shown` over the step's earlier lessons (this one left out), or None while too few."""
        earlier = [float(r["off_shown"]) for r in (results or []) if r is not said and self.same_step(r, said)][-RECENT:]
        if len(earlier) < FEWEST:
            return None
        earlier.sort()
        return earlier[int(len(earlier) * QUARTER)]

    def of(self, results: list, said: dict) -> bool:
        """Intention: True when this lesson's `off_shown` is under the step's own quarter mark."""
        mark = self.mark(results, said)
        shown = said.get("off_shown")
        return mark is not None and isinstance(shown, (int, float)) and float(shown) < mark
