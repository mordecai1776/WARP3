# WARP2/warp2/work/side/practice.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/practice.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/make/practice.py (turn), warp2/make/ledger.py,
#              warp2/work/side/step.py.
#  Description:
#    The general training phase's practice: whatever needs training most, and
#    has something to practise on, is practised this turn.
#  User intention (Andrew, 2026-09-24): "have a system to what needs the most
#    training it should also look for what it needs to pratice on."
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class PracticeStep(Step):
    """Practice on the biggest need."""

    verb = "practice_what_is_weakest"
    target = "state:make"
    produced = ("state:make", "state:models")
    learning = True

    def body(self) -> dict:
        """Intention: one practice turn; said in the thread."""
        from warp2.make.ledger import make_ledger
        from warp2.make.practice import turn
        loop = self.shared.loop
        said = turn(self.shared.state, getattr(loop, "store", None), getattr(loop, "fleet", None),
                    getattr(loop, "queue", None), make_ledger(self.shared.state))
        if said["did"] == "practised":
            self.shared.tell(f"Practice on what needs it most ({said['area']}, need {said['need']:.2f}): "
                             + ", ".join(f"{k} {v}" for k, v in said.items()
                                         if k not in ("did", "area", "need")))
        return said
