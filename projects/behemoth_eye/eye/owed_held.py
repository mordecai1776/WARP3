# WARP3/projects/behemoth_eye/eye/owed_held.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/owed_held.py
#  Used by   : warp2/work/side/eye.py (EyeStep._retrain_owed_held - the Eye turn);
#              warp2/work/side/tests/test_owed_held_pairs_are_paid_in_their_own_share.py.
#  Uses      : eye/eye.py (Eye._owed_held, Eye.train_set, Eye.block_set, Eye.token_pieces, Eye.paces,
#              Eye.used_by_master), eye/made.py (Made), eye/tensegrity/trainable.py (TrainingBudgetExpired);
#              (stdlib) time.
#  Description:
#    THE HELD PAIRS THE MASTER USED ARE RETRAINED IN A SHARE OF THEIR OWN. Read from the saved Eye on 2026-12-08:
#    of the 330 networks owed a retrain, 293 hold a token whose piece is kept - the held path reaches them - yet
#    each turn paid one ("user", 0.2 s, retrain_payments.jsonl). The held path ran only inside growth, after the
#    base concepts were divided out, with what was left of the turn; its first retrain met the turn's end and the
#    loop stopped there. So the same most-used pair was paid every turn and the other 292 waited for ever.
#    Here the owed held pairs are paid least-retrained first (most-used among equals; BUILD_LOG 2800), each from its own tokens' kept pieces (as Eye.train_held
#    does), for as long as the seconds given hold what the retrains so far measurably took. The first is always
#    paid. Nothing is paid that was not trained.
#  User intention (Andrew, muse-468, 2026-10-23): "when the master uses the subnetwork, of any kind it should
#    retrain that network. That way it doesn't do weird shit."
# ============================================================================
"""The owed held pairs retrained, as many as the time given holds."""
from __future__ import annotations

import time

# Intention: the made data a token brings when a pair has measured none (as Eye.train_held's default, RAW_MADE).
MADE_FALLBACK = 3


class OwedHeld:
    """Intention: one Eye's held pairs that the master used, retrained from their kept token pieces and paid."""

    def __init__(self, eye) -> None:
        """Intention: the Eye whose held pairs are owed."""
        self.eye = eye

    def _pieces(self, name: str) -> list:
        """Intention: the pair's tokens whose pieces are kept, each as (piece, it is this pair)."""
        holder = self.eye.concepts.pairs.get(name)
        tokens = [t for t in sorted(getattr(holder, "holds", None) or {}) if t in self.eye.token_pieces]
        return [(self.eye.token_pieces[t], True) for t in tokens]

    def _one(self, name: str, pieces: list, left: float) -> tuple:
        """Intention: one owed pair trained on its pieces within `left` seconds - taught as a weighted block when
        the time runs out first, as Eye.train_held does; (what it said, whether the time ran out)."""
        from .made import Made
        from .tensegrity.trainable import TrainingBudgetExpired
        amount = Made.of(self.eye.paces.setdefault(name, {})).next(MADE_FALLBACK)
        try:
            return self.eye.train_set(name, pieces, made=amount, limit=1, seconds=max(1e-6, left)), False
        except TrainingBudgetExpired:
            return self.eye.block_set(name, pieces, made=amount), True

    @staticmethod
    def waiting_longest(used, names: list) -> list:
        """Intention (BUILD_LOG 2800): the least retrained first, most used among equals. Measured 2026-12-08: most-used
        first paid "user" every turn (retrained 7 times, owed again each turn as the master uses it every turn) while
        the other 292 owed held pairs were never reached."""
        rows = getattr(used, "rows", {}) or {}
        return sorted(names, key=lambda n: (int(rows.get(n, {}).get("retrained", 0)),
                                            -int(rows.get(n, {}).get("used", 0))))

    def pay(self, seconds: float) -> list:
        """Intention: least retrained first (most used among equals); the first always, then one more only while what is left of `seconds` holds
        the most one retrain has taken so far. What each said, in order."""
        used = getattr(self.eye, "used_by_master", None)
        if used is None:
            return []
        began = time.monotonic()
        longest = 0.0
        paid = []
        for name in self.waiting_longest(used, self.eye._owed_held()):
            left = float(seconds) - (time.monotonic() - began)
            if paid and left < max(longest, 1e-6):
                break
            pieces = self._pieces(name)
            if not pieces:
                continue
            start = time.monotonic()
            knowledge, late = self._one(name, pieces, left)
            spent = time.monotonic() - start
            longest = max(longest, spent)
            used.paid(name, path="held", seconds=spent)
            paid.append({"concept": name, "tokens": len(pieces), "seconds_used": round(spent, 3),
                         "right_before": knowledge.get("right_before"), "right_after": knowledge.get("right_after")})
            if late:
                break
        return paid
