# WARP3/projects/master/repetition.py
#
# ============================================================================
#  Pathway   : WARP3/projects/master/repetition.py
#  Used by   : projects/master/tests/test_repetition.py; later, the trainer,
#              which asks this before every pass whether to take another one.
#  Uses      : stdlib only (dataclasses). NOTHING from warp2 — the proof runner
#              puts only this folder and the test folder on the path.
#  Description:
#    How many times a fixed set may be trained on before the returns vanish and
#    the damage starts: the default held at four passes, saturation detected
#    from the training accuracy rather than assumed, and an out-of-distribution
#    evaluation kept out of every set so the cost of repeating stays visible.
#  User intention (Andrew, 2026-08-31):
#    "These batches will have all the training that the model will ever do in
#    one big run." One big run is not one unbounded run — this file is where
#    the number of times through is decided and where the decision is shown its
#    own cost.
# ============================================================================
"""How many passes over a permanent set, and how the machine knows to stop.

Two results point opposite ways and both are real. Four hundred training runs
found up to four epochs of repeated data essentially free. A more recent single
paper found that at a fixed update budget, thirty-two passes over 1,600 samples
reached 39% where one pass over 51,200 reached 17%.

The reconciliation is that heavy repetition buys in-distribution capability and
pays for it out-of-distribution: measured -2.1 points held-out accuracy, -1.7
under prompt perturbation, and a calibration error of 0.204 against 0.145. For
a machine that must handle code it has never seen, those are exactly the costs
that bite. So the default is four, the stop is measured rather than assumed,
and the evaluation that would reveal the damage is never trained on.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# The default number of passes over a fixed set. Four, because that is where
# the returns were measured to still be essentially free, and because a default
# is what runs when nobody thought about it.
PASSES = 4

# The learning rate at which over-memorisation was measured to begin at the
# third pass, and the lower rate at which it was delayed past ten. The bound
# below moves with the rate rather than pretending one number covers both.
FAST_RATE = 2e-4
SLOW_RATE = 2e-5
SLOW_PASSES = 10

# Training accuracy at or above which repeating has saturated: the set is being
# recited rather than learned from. This is the ONE stopping signal that costs
# nothing, because training accuracy is produced by the pass that is running.
SATURATED_AT = 0.95

# How far the held-out reading may fall from its best before repeating has
# stopped paying, in points of accuracy. The measured damage at over-
# memorisation onset was -2.1; the bound is set inside it so the stop happens
# at the edge rather than after the fall.
OOD_MAY_FALL = 0.02

# How far calibration may drift from its best before the same is true. Measured
# 0.145 rising to 0.204 — a drift of about 0.06 — and calibration decays faster
# than accuracy, so it is watched separately rather than trusted to follow.
CALIBRATION_MAY_DRIFT = 0.04


class NeverTrained(ValueError):
    """Raised when something tries to put a held-out example into a set.

    Intention: THE COST OF REPEATING IS ONLY VISIBLE IF SOMETHING IS HELD BACK.
    Every reading in this file that says repetition has stopped paying comes
    from an evaluation the model has not seen. The moment one of those examples
    enters a batch, all of those readings become the training accuracy again,
    the damage becomes invisible, and this whole file starts approving passes it
    should be refusing. Hence a refusal at the door rather than a warning.
    """


# Intention: how many passes are allowed at a given learning rate. The bound is
# not a constant because the damage is not: onset was measured at the third
# pass at the fast rate and past the tenth at a rate ten times smaller. A
# caller who slows the rate has bought passes and should be given them.
def bound_for(learning_rate: float) -> int:
    rate = float(learning_rate)
    if rate <= 0:
        return PASSES
    if rate <= SLOW_RATE:
        return SLOW_PASSES
    if rate >= FAST_RATE:
        return PASSES
    reach = (FAST_RATE - rate) / (FAST_RATE - SLOW_RATE)
    return int(PASSES + round(reach * (SLOW_PASSES - PASSES)))


@dataclass(frozen=True)
class Reading:
    """What one pass over the set produced, as measured, not as hoped."""

    pass_number: int
    training_accuracy: float
    held_out_accuracy: float = 0.0
    calibration_error: float = 0.0

    # Intention: whether this pass is reciting. Named on the reading rather
    # than computed at the call site so that every place asking the question
    # asks it the same way and against the same number.
    @property
    def saturated(self) -> bool:
        return float(self.training_accuracy) >= SATURATED_AT


class HeldOut:
    """The evaluation that is never in any set, and the door that keeps it out."""

    def __init__(self, keys=()):
        self.keys = {str(key) for key in keys}

    def add(self, key: str) -> None:
        self.keys.add(str(key))

    def __len__(self) -> int:
        return len(self.keys)

    # Intention: the check a batch is meant to call before admitting anything.
    # Returns the reason, empty when there is none, matching how admission
    # answers everywhere else in this project so the two can be chained.
    def refuses(self, key: str) -> str:
        if str(key) in self.keys:
            return ("held-out evaluation examples are never trained on; "
                    "training this one would hide the cost of repeating")
        return ""

    # Intention: the same question when the caller is about to act on the
    # answer rather than report it. Raising is right here because a silent
    # leak into a set is not recoverable once the pass has run.
    def guard(self, key: str) -> None:
        why = self.refuses(key)
        if why:
            raise NeverTrained(f"{key}: {why}")

    # Intention: the leak found in bulk, for the case where a set already
    # exists and somebody wants to know whether it is honest before trusting
    # a single reading taken against this evaluation.
    def leaked_into(self, keys) -> tuple:
        return tuple(sorted(str(key) for key in keys if str(key) in self.keys))


@dataclass
class Repetition:
    """One set being trained over and over, and the decision to take another pass."""

    learning_rate: float = FAST_RATE
    readings: list = field(default_factory=list)

    @property
    def bound(self) -> int:
        return bound_for(self.learning_rate)

    @property
    def taken(self) -> int:
        return len(self.readings)

    # Intention: record what a pass produced. Add-only, like the sets it is
    # measuring, because a history that can be rewritten cannot show a fall.
    def record(self, reading: Reading) -> None:
        self.readings.append(reading)

    @property
    def best_held_out(self) -> float:
        scores = [float(one.held_out_accuracy) for one in self.readings]
        return max(scores) if scores else 0.0

    @property
    def best_calibration(self) -> float:
        scores = [float(one.calibration_error) for one in self.readings
                  if float(one.calibration_error) > 0]
        return min(scores) if scores else 0.0

    # Intention: THE DECISION. Empty means take another pass; anything else is
    # the reason to stop, in the caller's words rather than a code. The order
    # matters: the measured stops are asked BEFORE the counted one, so a set
    # that saturates at pass two is not repeated to four out of obedience.
    def stop_because(self) -> str:
        if not self.readings:
            return ""
        last = self.readings[-1]
        if last.saturated:
            return (f"training accuracy {last.training_accuracy:.3f} is at or "
                    f"above {SATURATED_AT}: the set is being recited, not "
                    f"learned from")
        fall = self.best_held_out - float(last.held_out_accuracy)
        if self.best_held_out > 0 and fall > OOD_MAY_FALL:
            return (f"held-out accuracy fell {fall:.3f} from its best "
                    f"{self.best_held_out:.3f}: repeating is now costing more "
                    f"out of distribution than it buys in")
        drift = float(last.calibration_error) - self.best_calibration
        if self.best_calibration > 0 and drift > CALIBRATION_MAY_DRIFT:
            return (f"calibration error drifted {drift:.3f} from its best "
                    f"{self.best_calibration:.3f}: the model is becoming "
                    f"confident faster than it is becoming right")
        if self.taken >= self.bound:
            return (f"{self.taken} pass(es) taken and the bound at learning "
                    f"rate {self.learning_rate:g} is {self.bound}")
        return ""

    def may_continue(self) -> bool:
        return not self.stop_because()

    # Intention: the reading a person gets. It carries the reason to stop and
    # the two costs side by side, because a report that showed only how much
    # was learned would be the exact blindness this file exists to prevent.
    def standing(self) -> dict:
        last = self.readings[-1] if self.readings else None
        why = self.stop_because()
        return {
            "passes_taken": self.taken,
            "bound": self.bound,
            "learning_rate": self.learning_rate,
            "training_accuracy": float(last.training_accuracy) if last else 0.0,
            "held_out_accuracy": float(last.held_out_accuracy) if last else 0.0,
            "best_held_out": self.best_held_out,
            "calibration_error": float(last.calibration_error) if last else 0.0,
            "saturated": bool(last.saturated) if last else False,
            "may_continue": not why,
            "why": why or (f"{self.taken} of {self.bound} pass(es) taken; "
                           f"nothing measured says stop"),
        }
