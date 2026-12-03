# WARP3/warp2/models/turn_wait.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/turn_wait.py
#  Used by   : warp2/models/roster.py (_house: each house ask's wait);
#              warp2/chat_learning/simulate.py (converse: its asks keep to
#              the turn); tests.
#  Uses      : projects/behemoth_eye/eye/turn_clock.py (the turn's clock).
#  Description:
#    Work that has said its model asks keep to the turn it runs in: there,
#    a house ask waits no longer than what is left of the turn, and an ask
#    made after the turn has ended is not sent. Everywhere else the wait
#    is the model's learned patience, as before.
#    Why (BUILD_LOG 2423): on 2026-11-29 one train_chat turn, given 600 s,
#    ran over 40 minutes: granite-4.1-3b, streamed from the book at about
#    58 s a token, took 581 s and 578 s for 10 tokens each, and the turn's
#    end was only looked at between asks.
#  User intention (Andrew, 2026-09-24): "if there really has to be one make
#    it adaptive" - the wait stays the learned one; the turn only shortens it.
# ============================================================================
"""A model ask's wait, kept inside the turn when the work asking says so."""
from __future__ import annotations

from contextlib import contextmanager

# Intention: below this many seconds left, an answer cannot come back in time; the ask is not sent.
LEAST_SECONDS = 1.0

_KEEPING: list = []


@contextmanager
def asks_keep_to_the_turn():
    """Intention: inside this block, house asks wait no longer than what is left of the open turn."""
    _KEEPING.append(True)
    try:
        yield
    finally:
        _KEEPING.pop()


class TurnWait:
    """Intention: one ask's wait - the learned budget, or the turn's remainder when that is sooner."""

    def __init__(self, budget: float) -> None:
        """Intention: `budget` is the model's learned patience in seconds."""
        self.budget = float(budget)
        self.left = self._left()
        # Intention: True when the turn, not the model's patience, set the wait (a miss then is not the model's).
        self.by_turn = self.left is not None and self.left < self.budget
        self.seconds = min(self.budget, self.left) if self.by_turn else self.budget

    @staticmethod
    def _left():
        """Intention: seconds left in the open turn while asks keep to it; None when they do not or no turn is open."""
        if not _KEEPING:
            return None
        try:
            from projects.behemoth_eye.eye.turn_clock import current
        except ImportError:  # fault: ok - no Eye on the path is no turn, as before
            return None
        clock = current()
        return None if clock is None else clock.left()

    def spent(self) -> bool:
        """Intention: whether the turn has too little left for an answer to come back - then the ask is not sent."""
        return self.by_turn and self.seconds < LEAST_SECONDS
