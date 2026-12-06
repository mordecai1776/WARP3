# WARP3/warp2/chat_learning/even_share.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/chat_learning/even_share.py
#  Used by   : warp2/chat_learning/learning.py (ChatLearning._act - the lessons' time shared among seeing, teaching
#              and speaking), warp2/chat_learning/tests/test_the_lessons_time_is_shared_evenly.py.
#  Uses      : projects/behemoth_eye/eye/lesson_look.py (TurnLeft - what is left of the turn).
#  Description:
#    WHAT IS LEFT OF THE TURN, SHARED EVENLY AMONG THE PARTS STILL TO RUN. A chat lesson is three parts in order -
#    the conversation looked at in its one instance, each agreed tag trained, the answer learned to say. Measured
#    2026-12-06 on a 300 s turn: the looks took 302 s, the tag training 161 s more, and saying got one step (0.3 s),
#    so the Eye could never say an answer. Now each part is given its even share of what is left when it starts;
#    what one part leaves unused goes to the parts after it. Outside a turn nothing is limited (None).
#  User intention (Andrew, 2026-12-05 19:31): "The chat should work and be trained the same way as the rest of
#    it". (2026-10-02): "long waits for a possible failure are not acceptable". BUILD_LOG 2710.
# ============================================================================
"""What is left of a turn, shared evenly among the parts still to run."""
from __future__ import annotations


class EvenShare:
    """Intention: the parts still to run, and each one's share of the turn when it starts."""

    def __init__(self, parts: int) -> None:
        """Intention: how many parts the time is shared among."""
        self.parts = max(1, int(parts))

    def next(self):
        """Intention: the next part's seconds - what is left of the turn over the parts still to run, this one
        included; None outside a turn."""
        from projects.behemoth_eye.eye.lesson_look import TurnLeft
        left = TurnLeft.seconds()
        parts = self.parts
        self.parts = max(1, parts - 1)
        return None if left is None else max(0.0, float(left)) / parts
