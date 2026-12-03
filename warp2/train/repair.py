# WARP3/warp2/train/repair.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/repair.py
#  Used by   : warp2/work/loop.py (whether to train on a refusal and try the
#              same unit again, and when to stop and hand it to another model),
#              warp2/models/worker.py (which model not to use again).
#  Uses      : the store, warp2/settings.py.
#  Description:
#    Train on the mistake, do the task again, and count. At the cap, the model
#    changes and the count starts over for the new one.
#  User intention (Andrew, 2026-09-11):
#    "when a mistake is made it should be added to the training weighted to
#    where it needs to be and then that training should be done and then the
#    task should be done again and that should repeat until a set amount of
#    times has been met and it changes models or it makes something useable."
#
#    THE CAP IS THREE, AND IT IS NOT ARBITRARY. arXiv 2604.10508 measured
#    iterative self-repair across model scales and benchmarks and found "most
#    gains concentrate in the first two rounds" — a fourth round is almost all
#    cost. Three gives the second round's gain, one round of slack, and then
#    the answer to "this model is not going to get it" without spending an
#    afternoon proving it.
#
#    AND THE COUNT STARTS OVER WHEN THE MODEL CHANGES, because the count is a
#    statement about a model's attempts at this unit and not about the unit. A
#    fresh model inheriting a spent count would be handed the work and
#    immediately judged to have failed at it.
# ============================================================================
from __future__ import annotations

from warp2.settings import number

# How many train-and-try-again rounds one model gets on one unit.
ROUNDS = number("WARP3_REPAIR_ROUNDS", 3, minimum=1)

# What the record calls these. One spelling, here.
ROUNDS_AT = "repair_rounds"
SPENT = "spent_model"


class Repair:
    """How many times this unit has been trained on and tried again."""

    def __init__(self, store, cap: int = 0) -> None:
        """Intention: keep the store and the most repair rounds a unit may have, using the file default when none is given."""
        self.store = store
        self.cap = int(cap or ROUNDS)

    def rounds(self, item_id: str) -> int:
        """How many rounds the current model has had on this unit."""
        if self.store is None or not item_id:
            return 0
        facts = self.store.current(subject=str(item_id), attr=ROUNDS_AT)
        if not facts:
            return 0
        try:
            return max(0, int(float(facts[0]["value"])))
        except (TypeError, ValueError):
            return 0

    def took_a_round(self, item_id: str, said: str = "") -> int:
        """Count one round of train-then-try-again, and say which one it was.

        Intention: counted when the round is TAKEN, not when it is judged. A
        round that ends in a crash still spent the model's chance, and not
        counting it is how a unit sits in the same loop for ever.
        """
        if self.store is None or not item_id:
            return 0
        been = self.rounds(item_id) + 1
        self.store.assert_fact(str(item_id), "has", attr=ROUNDS_AT, value=str(been))
        if said:
            self.store.assert_fact(str(item_id), "has", attr="repair_said",
                                   value=str(said)[:400])
        return been

    def may_try_again(self, item_id: str) -> bool:
        """Whether this model still has a round left on this unit."""
        return self.rounds(item_id) < self.cap

    def spent(self, item_id: str) -> bool:
        """Whether this model has had every round it is going to get."""
        return not self.may_try_again(item_id)

    def hand_over(self, item_id: str, model: str) -> dict:
        """This model is done with this unit; the next one starts fresh.

        Intention: THE SPENT MODEL IS NAMED, NOT JUST THE FACT OF SPENDING. A
        unit that only knows it has changed models once cannot avoid changing
        back to the one that already failed it, which is a loop with extra
        steps.
        """
        if self.store is None or not item_id:
            return {"handed_over": False, "was": "", "rounds": 0}
        was = self.instead_of(item_id)
        if model:
            self.store.assert_fact(str(item_id), "has", attr=SPENT, value=str(model))
        self.store.assert_fact(str(item_id), "has", attr=ROUNDS_AT, value="0")
        return {"handed_over": True, "was": str(model or was), "rounds": 0}

    def instead_of(self, item_id: str) -> str:
        """The model that already had its rounds on this unit, if any."""
        if self.store is None or not item_id:
            return ""
        facts = self.store.current(subject=str(item_id), attr=SPENT)
        return str(facts[0]["value"]) if facts else ""

    def cleared(self, item_id: str) -> None:
        """The unit made something usable. Nothing is owed on it any more.

        Intention: Andrew's other ending — "or it makes something useable". The
        count has to be cleared on success as well as on handing over, or a
        unit that succeeds on its third round carries a spent count into
        whatever it is asked next.
        """
        if self.store is None or not item_id:
            return
        self.store.assert_fact(str(item_id), "has", attr=ROUNDS_AT, value="0")

    def says(self, item_id: str) -> dict:
        """Where this unit stands, in the words a person would use."""
        been = self.rounds(item_id)
        return {"item": str(item_id), "rounds": been, "cap": self.cap,
                "may_try_again": been < self.cap,
                "instead_of": self.instead_of(item_id)}
