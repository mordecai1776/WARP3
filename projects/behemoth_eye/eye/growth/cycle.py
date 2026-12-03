# WARP3/projects/behemoth_eye/eye/growth/cycle.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/growth/cycle.py
#  Used by   : eye/eye.py (Eye.grow, and the record of every pair made from
#              data), growth/__init__.py.
#  Uses      : growth/fork.py, growth/measure.py; (stdlib) datetime.
#  Description:
#    The creation cycle, from the Eye's knowledge: see a gap -> choose the
#    role -> reserve its identity -> fork the affected part -> make the
#    change -> train -> measure on held-back pieces -> commit or roll back ->
#    write a receipt. A change is kept when the Eye does at least as well on
#    the held-back pieces as before. When nothing is held back, a change
#    that needs a measure (a setting, a retirement, a merge) is undone, since
#    nothing proves it; a pair made from evidence in the data (hidden,
#    synthetic, a count pattern) is kept and its receipt says it was not
#    measured.
#  User intention (the Eye's knowledge): "Every learning change goes through
#    probe -> measure -> commit or roll back."
# ============================================================================
"""The creation cycle, and its receipts."""
from __future__ import annotations

from datetime import datetime, timezone

from .fork import Fork
from .measure import score


class CreationCycle:
    """Tries changes on an Eye and keeps a receipt for each."""

    def __init__(self) -> None:
        """Intention: no receipts and no reserved names yet."""
        self.receipts: list = []
        self.reserved: set = set()
        # Intention: the Eye's score as it stands after the last trial, so
        # the next trial in the same round does not measure it again. It is
        # forgotten whenever anything else may have changed the Eye.
        self.known = None

    def trial(self, eye, role: str, name: str, why: str, change, touched: list = (),
              needs_measure: bool = True) -> dict:
        """One change, measured, then kept or undone.

        Intention: `change` makes the change (and trains what it made). The
        name is reserved while the change is on trial, so nothing else can
        take it.
        """
        if name in self.reserved:
            return self._receipt(role, name, why, None, None, 0, "refused: already on trial")
        self.reserved.add(name)
        try:
            before, held = self.known if self.known is not None else score(eye)
            fork = Fork(eye, list(touched))
            change()
            after, _ = score(eye)
            if before is None or after is None:
                keep = not needs_measure
                decision = "kept (not measured)" if keep else "undone: nothing held back to measure on"
            else:
                keep = after >= before
                decision = "kept" if keep else "undone: did worse on held-back pieces"
            if not keep:
                fork.undo(eye)
            self.known = (after, held) if keep else (before, held)
            return self._receipt(role, name, why, before, after, held, decision)
        finally:
            self.reserved.discard(name)

    def record(self, role: str, name: str, why: str) -> dict:
        """Intention: a receipt for a pair made straight from evidence in the data."""
        return self._receipt(role, name, why, None, None, 0, "kept (made from evidence, not measured)")

    def _receipt(self, role, name, why, before, after, held, decision) -> dict:
        """Intention: what was tried, why, what it measured, and what was decided — kept in order."""
        receipt = {"when": datetime.now(timezone.utc).isoformat(), "role": str(role), "name": str(name),
                   "why": str(why), "before": before, "after": after, "held": int(held),
                   "decision": decision}
        self.receipts.append(receipt)
        return receipt
