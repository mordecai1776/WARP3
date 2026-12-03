# WARP3/warp2/train/competence.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/competence.py
#  Used by   : warp2/work/loop.py (how much of the machine's time training gets).
#  Uses      : warp2/train/mistakes.py (the running tally at the door),
#              warp2/settings.py.
#  Description:
#    How much of what it is asked to do it actually manages, and from that how
#    much of the machine's time training should have.
#  User intention (Andrew, 2026-09-11):
#    "Most of what it does should be training until it becomes more competent."
#    And, asked how big the share should be: "it should be a training amount
#    that is connected to how much it is able to do when it is asked to do
#    somthing. So it will be a lot at first and then go down as it makes less
#    mistakes."
#
#    So the share is not a setting and not a schedule. It is one minus how well
#    it is doing, between a ceiling and a floor. A machine that gets everything
#    refused spends most of its time training; a machine that gets everything
#    accepted spends a twentieth of it, which is the cadence the loop already
#    had. Nothing has to decide when to stop training hard — it stops on its
#    own, because it stopped needing to.
#
#    READ FROM THE TALLY AT THE DOOR, and not from any lane. This was first
#    built on the write lane, which was wrong in the worst possible direction:
#    a refused write never reaches that lane at all, because the gate refuses
#    inside `pathway.act` before `Writes.write` is called. MEASURED on the live
#    record 2026-09-11 — 115 accepted writes in the write lane and ZERO
#    refusals, against 140 refusals of `write_file` in the pathway journal over
#    the same twelve days. This would have read that machine as perfectly
#    competent and given training the floor, at the exact moment it was getting
#    more than half its work turned away. See warp2/train/mistakes.py for why
#    the count is kept as a decaying number instead.
# ============================================================================
from __future__ import annotations

from warp2.settings import fraction
from warp2.train.mistakes import Mistakes

# How little tallied work is too little to call it a measurement. Below this the
# answer is "not measured", and an unmeasured machine trains at the ceiling,
# because one that has not yet shown it can do anything is exactly the case
# Andrew described as "a lot at first".
LEAST = fraction("WARP3_COMPETENCE_LEAST", 5.0, minimum=1.0)

# The most of the machine's time training may have, and the least. The ceiling
# is "most of what it does"; the floor is the twentieth the loop already gave
# it, which is where a machine that no longer makes mistakes ends up.
MOST_TIME = fraction("WARP3_TRAIN_SHARE_MOST", 0.8, minimum=0.05)
LEAST_TIME = fraction("WARP3_TRAIN_SHARE_LEAST", 0.05, minimum=0.001)


class Competence:
    """How much of what it tries actually lands, and what that buys training."""

    def __init__(self, store=None, mistakes=None) -> None:
        """Intention: keep the mistakes record that competence is read from, made from the store if none is given."""
        self.mistakes = mistakes if mistakes is not None else Mistakes(store)

    def measured(self) -> dict:
        """Accepted against refused, over the recent record.

        Intention: the tally decays on every write, so this is a moving average
        over roughly the last fifty and not a lifetime ratio. A lifetime ratio
        could never recover from a bad first week, and the share would stay
        high long after it stopped being deserved.
        """
        try:
            tally = self.mistakes.door()
        except Exception:
            # Intention: a training budget must never be the thing that stops
            # the run, and the safe direction for a reading nobody could take
            # is more training.
            tally = {"accepted": 0.0, "refused": 0.0}
        accepted = max(0.0, float(tally.get("accepted") or 0.0))
        refused = max(0.0, float(tally.get("refused") or 0.0))
        total = accepted + refused
        return {"accepted": round(accepted, 2), "refused": round(refused, 2),
                "attempts": round(total, 2),
                "able": round(accepted / total, 4) if total else 0.0,
                "basis": "measured" if total >= float(LEAST) else "unmeasured"}

    def share(self) -> dict:
        """How much of the machine's time training should have, and why.

        Intention: a straight line from the ceiling to the floor. There is no
        curve to argue about and nothing to tune — the only two numbers are the
        two ends, and both of them mean something a person can say out loud.
        """
        reading = self.measured()
        able = 0.0 if reading["basis"] == "unmeasured" else float(reading["able"])
        share = float(MOST_TIME) - able * (float(MOST_TIME) - float(LEAST_TIME))
        return {**reading, "able": round(able, 4),
                "share": round(max(float(LEAST_TIME), min(float(MOST_TIME), share)), 4)}

    def says(self) -> str:
        """What this is, in the words a person would use."""
        reading = self.share()
        if reading["basis"] == "unmeasured":
            return (f"nothing measured yet ({reading['attempts']} attempts) — "
                    f"training gets {reading['share']:.0%} of the time")
        return (f"{reading['accepted']} accepted of {reading['attempts']} recent "
                f"attempts ({reading['able']:.0%}) — training gets "
                f"{reading['share']:.0%} of the time")
