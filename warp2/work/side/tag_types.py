# WARP3/warp2/work/side/tag_types.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tag_types.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/tags/proposals.py (turn), warp2/make/ledger.py,
#              warp2/work/side/step.py.
#  Description:
#    General training's turn at the tag system: one new tag type proposed by
#    a model, checked by code, judged by every model and decided by the
#    arbiter. Said in the thread.
#  User intention (Andrew, 2026-09-24): new tag types are made by the models;
#    their application is automatic.
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class TagTypesStep(Step):
    """One new tag type, proposed and decided."""

    verb = "propose_tag_types"
    target = "state:tags"
    produced = ("state:tags",)
    learning = True

    def body(self) -> dict:
        """Intention: one proposal turn with the loop's store, models and book of types."""
        from warp2.make.ledger import make_ledger
        from warp2.tags.proposals import turn
        loop = self.shared.loop
        book = getattr(loop, "tag_types", None)
        if book is None or getattr(loop, "fleet", None) is None:
            return {"did": "nothing", "why": "no models or no book of tag types"}
        said = turn(loop.store, loop.fleet, book, make_ledger(self.shared.state))
        if said.get("did") not in (None, "nothing"):
            self.shared.tell(f"Tag types: {said.get('at_model')} proposed '{said.get('name', '?')}' "
                             f"({said.get('family', '?')}) — {said['did']}: {said.get('why', '')}.")
        return said
