# WARP2/warp2/work/side/tag_catchup.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tag_catchup.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/make/tag_catchup.py (turn), warp2/make/ledger.py,
#              warp2/work/side/step.py.
#  Description:
#    The general training phase's turn at tagging: the newest thing made that
#    not every model has tagged is tagged by every model that has not.
#  User intention (Andrew, 2026-09-24): "lets have the newest things made
#    during the run that were not tagged by everything be tagged by
#    everything in the general training".
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class TagCatchUpStep(Step):
    """Every model tags what it has not."""

    verb = "tag_what_all_have_not"
    target = "state:make"
    produced = ("state:make",)
    learning = True

    def body(self) -> dict:
        """Intention: one made thing tagged by every missing model; said in the thread."""
        from warp2.make.ledger import make_ledger
        from warp2.make.tag_catchup import turn
        loop = self.shared.loop
        said = turn(self.shared.state, getattr(loop, "fleet", None), make_ledger(self.shared.state))
        if said["did"] == "tagged":
            self.shared.tell(f"Tagging: {said['answered']} of {said['asked']} models that had not tagged "
                             f"'{said['what']}' ({said['level']}) did now.")
        return said
