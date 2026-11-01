# WARP2/warp2/work/side/pairs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/pairs.py
#  Used by   : warp2/work/side/turns.py, warp2/work/side/progress.py
#              (PairsStep.level).
#  Uses      : warp2/train/block_pairs.py (BlockPairs.train_step, through
#              Shared.pairs), warp2/work/side/step.py, warp2/work/side/shared.py.
#  Description:
#    One turn of teaching the WARP's Eye from the training blocks: each
#    domain is a part of the Eye (the verb keeps its old name so the record
#    of its turns carries on).
#  User intention (Andrew, 2026-09-19):
#    "get the eye in place of the pop network in all places where the master
#    is the entire eye and all the rest are just parts."
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class PairsStep(Step):
    """One turn of block teaching for the Eye's block parts.

    Intention: it is training, so its share follows competence like the rest.
    """

    verb = "train_pairs"
    target = "component:pairs"
    produced = ("state:models",)
    learning = True

    def body(self) -> dict:
        """Intention: teach, then say how each domain's pair does on what it has not seen."""
        got = self.shared.pairs.train_step()
        checked = ", ".join(f"{d} {round(100 * c['normal']['accuracy'])}%/{round(100 * c['inverse']['accuracy'])}%"
                            for d, c in got.checked.items())
        self.shared.tell(
            f"Eye blocks: taught {got.blocks} blocks ({got.walked_to} of {got.of} walked); "
            f"held-back right, normal/inverse: {checked or 'nothing yet'}",
            blocks=got.blocks, domains=got.domains)
        return got.as_dict()

    def level(self, value) -> float | None:
        """The mean held-back accuracy of the normal networks, or None with nothing checked.

        Intention (2026-10-09, fix 6.1): this is the measure the turn says it
        is for — how the parts do on blocks they were not taught — so its rise
        is this step's learning progress (warp2/work/side/progress.py).
        """
        checked = (value or {}).get("checked") or {}
        right = [float(c["normal"]["accuracy"]) for c in checked.values()
                 if isinstance(c, dict) and isinstance((c.get("normal") or {}).get("accuracy"), (int, float))]
        return sum(right) / len(right) if right else None
