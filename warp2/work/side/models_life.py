# WARP2/warp2/work/side/models_life.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/models_life.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/models/lifecycle/tend.py (Tending), warp2/work/side/step.py,
#              warp2/work/side/shared.py (tell).
#  Description:
#    The fleet's life as one side step: each turn makes at most one change —
#    retire a model not worth keeping, enlist one Ollama already holds, or
#    start pulling one new model from the Hub — and says what it did.
#  User intention (Andrew, 2026-09-23): "look for new models to add in the mix
#    and try with everything along with a system to remove models that are
#    deemed not worthy to keep."
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class ModelLifeStep(Step):
    """One turn of finding, trying and retiring models."""

    verb = "tend_the_fleet"
    target = "fleet:models"
    produced = ("state:models",)

    def body(self) -> dict:
        """Intention: nothing happens without a fleet to judge; a change is told to Andrew."""
        loop = getattr(self.shared, "loop", None)
        fleet = getattr(loop, "fleet", None)
        if fleet is None:
            return {"did": "nothing", "why": "no fleet in this sitting"}
        from warp2.models.lifecycle.tend import Tending
        said = Tending(self.shared.root, self.shared.state, fleet,
                       refresh=getattr(loop, "refresh_fleet", None)).turn()
        if said.get("did") in ("retired", "enlisted", "pulling", "pull pulled", "pull failed",
                               "retire retired", "retire failed"):
            self.shared.tell(f"Models: {said['did']} {said.get('model', '')} — {said.get('why') or said.get('said') or ''}",
                             model=said.get("model", ""))
        return said
