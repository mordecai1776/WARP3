# WARP3/warp2/work/side/wise_men.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/wise_men.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/wise_men/rounds.py (WiseRound), warp2/models/roster.py
#              (read — who is legacy), the loop's fleet, the shared
#              training-block ingestor, warp2/work/side/step.py.
#  Description:
#    One stage of a 3 wise men round each turn (warp2/wise_men). Chat only;
#    the older chat learning (warp2/work/side/chat.py) stays for the warp's
#    own work. It is practice, so its share of the machine follows competence.
#  User intention (Andrew, 2026-10-08):
#    "Lets have the old system in there as well it is for self work and the
#    3 wise men is just for chat."
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class WiseMenStep(Step):
    """One stage of 3 wise men training."""

    verb = "train_wise_men"
    target = "practice:chat"
    produced = ("state:wise_men", "state:training_blocks")
    learning = True

    def body(self) -> dict:
        """Intention: run the stage due, and say what it did."""
        from warp2.models.roster import read
        from warp2.wise_men.rounds import WiseRound
        loop = getattr(self.shared, "loop", None)
        fleet = getattr(loop, "fleet", None)
        got = WiseRound(self.shared.state, fleet, read(self.shared.root), self.shared.ingestor).turn()
        said = got.get("did") or ", ".join(f"{k} {v}" for k, v in got.items()
                                           if k in ("asked", "judged", "from", "answers", "best_by"))
        self.shared.tell(f"3 wise men [{got.get('stage')}]: {said}", **{"stage": got.get("stage")})
        return got
