# WARP2/warp2/wise_men/judges.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/wise_men/judges.py
#  Used by   : warp2/wise_men/rounds.py (WiseRound).
#  Uses      : the fleet it is given (names), the roster entries it is given
#              (warp2/models/roster.py read), the ledger it is given
#              (warp2/chat_learning/ledger.py trust), warp2/train/learners.py
#              (is_learner — the one rule for who is a learner).
#  Description:
#    Who votes, and how much each vote counts. Every model in the fleet votes.
#    A legacy model — one the roster marks `"legacy": true`, or one training
#    does not train (warp2/train/learners.py is_learner), so it never changes
#    — counts 1 every time: it is the known point. A learner counts by its
#    trust in the ledger (how closely its votes have matched what was agreed), so a
#    learner that drifts loses weight and the fixed ones hold the line.
#  User intention (Andrew, 2026-10-08):
#    "There should be a legacy model that is never trained or changed and
#    that will act like a known point. With just a few in there doing the
#    judging and voting it should stay on track."
# ============================================================================
from __future__ import annotations


class Judges:
    """The voters, and the weight of each one's vote."""

    def __init__(self, fleet, roster: list) -> None:
        """Intention: the fleet says who is here; the roster says who never changes."""
        self.fleet = fleet
        self.entries = {str(e.get("name")): e for e in roster if isinstance(e, dict)}

    def all(self) -> list:
        """Intention: every model the fleet has, in a fixed order."""
        if self.fleet is None:
            return []
        return sorted(self.fleet.names())

    def is_legacy(self, name: str) -> bool:
        """Intention: marked legacy, or not a model training trains — either way it never changes, so it is a known point.

        Intention (2026-10-09, fix 6.2, check E2): "not trained" is read from
        the one rule training itself uses (`is_learner`), not from `trainable`.
        """
        from warp2.train.learners import is_learner
        entry = self.entries.get(str(name), {})
        return bool(entry.get("legacy")) or not is_learner(str(name), entry)

    def legacy(self) -> list:
        """Intention: the known points among the voters."""
        return [name for name in self.all() if self.is_legacy(name)]

    def weight(self, name: str, ledger) -> float:
        """Intention: a legacy vote is always 1; a learner's vote is its trust."""
        return 1.0 if self.is_legacy(name) else float(ledger.trust(name))
