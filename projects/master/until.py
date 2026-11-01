# WARP2/projects/master/until.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/until.py
#  Used by   : projects/master/tests/test_until.py; later, the master's own
#              training, which is the one thing in this machine allowed to try
#              a thing more than once.
#  Uses      : projects/master/trust.py (whether an evaluator may be looped
#              against at all), projects/master/confidence.py (what each
#              attempt is worth as an example). Stdlib otherwise.
#  Description:
#    Try, be checked, and try again — bounded, and only where the evaluator has
#    earned the right to be the thing that says no. Every attempt, including
#    every failure, comes back as an example carrying its own complaint.
#  User intention (Andrew, 2026-08-31):
#    "it will continue to try then train on what it got wrong with the
#    confidence tag and other tags from the system and then try again until it
#    passes… as long as their is an evaluator that is trusted and when not it
#    will only train once same as the other model."
# ============================================================================
"""The train-until-right loop, with the two bounds the evidence requires.

Retrying against a verifier raises how reliably a model does what it could
already sometimes do; it was measured NOT to add capability, and to narrow
exploration. And a loop pointed at a verifier that can be fooled does not
converge on correct work — it converges on the exploit. So the loop is capped,
and it may only be pointed at an evaluator that has earned it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

if __package__:
    from . import confidence, trust
else:
    import confidence
    import trust

# How many times one thing may be attempted before the loop gives up and says
# so. Small, because the gains were measured to fall away after two or three
# rounds — a loop that runs twenty times is not learning, it is searching for
# something that fools the check.
MAX_ATTEMPTS = 3

# How the loop can end. PASSED is the only success. SPENT means the attempts
# ran out with the thing still failing, which is a real result and is recorded
# as one rather than as an error. ONCE means there was no evaluator worth
# looping against, so it was tried a single time. REFUSED means it was never
# attempted, and why.
PASSED = "passed"
SPENT = "spent"
ONCE = "once"
REFUSED = "refused"


@dataclass(frozen=True)
class Attempt:
    """One try, and everything about it worth learning from.

    Intention: A FAILED ATTEMPT IS AN EXAMPLE, NOT A DISCARD. The complaint is
    what the check said, in its own words, so the next attempt is shown the
    thing it must fix rather than being told only that it was wrong.
    """

    number: int
    passed: bool
    produced: str
    complaint: str = ""
    weight: float = 0.0
    tags: tuple = ()


@dataclass(frozen=True)
class Settled:
    """How it ended, and everything it produced on the way."""

    outcome: str
    attempts: tuple
    tries: int
    why: str
    cluster_result: dict | None = None

    @property
    def worked(self) -> bool:
        return self.outcome == PASSED


# Intention: WHETHER THIS MAY BE A LOOP AT ALL. The question is asked of the
# evaluator before anything is attempted, because deciding afterwards would
# mean the first attempt has already been made against a checker nobody
# vouched for — and the whole point of the bound is that it applies before the
# expensive part.
def may_loop(standings) -> bool:
    return any(trust.may_authorise_retry(row) for row in standings
               if row.kind == trust.EXECUTION)


# Intention: how many tries this thing gets, which is the cap when the
# evaluator earned a loop and exactly one when it did not. Stated as a number
# rather than as a branch so a caller can report it before starting.
def tries_allowed(standings, cap: int = MAX_ATTEMPTS) -> int:
    return max(1, int(cap)) if may_loop(standings) else 1


# Intention: what one attempt is worth as a training example. A pass is worth
# what the verifier that saw it is worth; a failure is worth having too, at the
# confidence its check earned, because the complaint is the signal. Both go
# through the same weighing, so a failure cannot quietly arrive unweighted.
def worth(passed: bool, verdict_weight: float, bins=None) -> float:
    reading = confidence.from_verdict(passed, verdict_weight)
    weighed = confidence.weigh(reading, bins)
    if not weighed["usable"]:
        # Intention: a stale scale produces no weight at all rather than a
        # guessed one. Training at an invented weight is how a calibration that
        # has quietly drifted becomes an error trained in.
        return 0.0
    if passed:
        return float(weighed["weight"])
    # Intention: a failure's weight comes from how much the CHECK is believed,
    # not from how wrong the answer was. A confident no is a strong example; an
    # unreliable no is a weak one, whatever it was about. `from_verdict` reads
    # a failure as zero — correctly, as confidence in the ANSWER — so the
    # example's weight is taken from the verdict's own standing instead.
    return round(max(0.0, min(1.0, float(verdict_weight))), 6)


# Intention: THE LOOP, and everything about it that is bounded is bounded here
# in one place. `attempt` produces something and is given the complaints so far;
# `check` returns verdicts for what it produced. Neither is called more than the
# allowance, and the allowance is decided before the first call.
def until(attempt, check, standings, cap: int = MAX_ATTEMPTS, bins=None,
          tags=(), data_pool=None, label: str = "", state_dir=None) -> Settled:
    allowance = tries_allowed(standings, cap)
    looping = allowance > 1
    made: list = []
    complaints: list = []

    for number in range(1, allowance + 1):
        produced = attempt(number, tuple(complaints))
        verdicts = list(check(produced))
        settled = trust.settle(verdicts, standings)
        passed = bool(settled["passed"])
        weight = worth(passed, float(settled["for"] if passed else settled["against"]), bins)
        complaint = "" if passed else str(settled["why"])
        made.append(Attempt(number=number, passed=passed, produced=produced,
                            complaint=complaint, weight=weight,
                            tags=tuple(tags)))
        if passed:
            cluster_result = None
            # User intention (Andrew, 2026-09-27):
            # "When any training hits 100% certiny when reading something it should switch from a little data out to a big data in style...
            # and if it is training and it hits this it trains like this on all of its data in that thing like this.
            # this will be how all training is done but expecialy for the eye and the master"
            # "also make sure all eye networks are always trying to murge into one. but always keep networks for each concept"
            try:
                try:
                    from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine
                except (ImportError, ModuleNotFoundError):
                    import sys
                    from pathlib import Path
                    warp2_root = Path(__file__).resolve().parents[2]
                    if str(warp2_root) not in sys.path:
                        sys.path.insert(0, str(warp2_root))
                    from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine

                # Intention (2026-10-16): no state given means none to write —
                # a bare "state" path wrote into the real WARP2/state from tests.
                from warp2.train.scratch_state import scratch_state
                engine = CentroidClusterTrainingEngine(state_dir=state_dir or scratch_state())
                cluster_label = label or (tags[0] if tags else "master_task")
                items_to_train = []
                if data_pool is not None:
                    raw_items = data_pool.all() if hasattr(data_pool, "all") else list(data_pool)
                    for idx, it in enumerate(raw_items):
                        if hasattr(it, "body"):
                            items_to_train.append({
                                "id": getattr(it, "key", f"{cluster_label}_{idx}"),
                                "data": str(it.body),
                                "certainty": (1.0 if idx == 0 else 0.8),
                                "label": getattr(it, "specialty", cluster_label),
                            })
                        elif isinstance(it, dict):
                            items_to_train.append(it)
                        else:
                            items_to_train.append({
                                "id": f"{cluster_label}_{idx}",
                                "data": str(it),
                                "certainty": (1.0 if idx == 0 else 0.8),
                                "label": cluster_label,
                            })
                else:
                    for idx, att in enumerate(made):
                        items_to_train.append({
                            "id": f"{cluster_label}_att_{att.number}",
                            "data": str(att.produced),
                            "certainty": (1.0 if att.passed else att.weight),
                            "label": cluster_label,
                            "complaint": att.complaint,
                        })

                if items_to_train:
                    cluster_result = engine.process_dataset(label=cluster_label, dataset=items_to_train)
            except Exception:
                pass

            try:
                from projects.behemoth_eye.eye.warp_eye import WarpEye
                # Intention (2026-10-16): with no state, the Eye kept in memory only, not the real one.
                we = WarpEye.for_state(state_dir)
                we.eye.grow(seconds=0.1)
            except Exception:
                pass

            return Settled(outcome=PASSED, attempts=tuple(made), tries=number,
                           why=f"passed on attempt {number} of {allowance}",
                           cluster_result=cluster_result)
        complaints.append(complaint)

    if not looping:
        return Settled(outcome=ONCE, attempts=tuple(made), tries=len(made),
                       why=("no evaluator here has earned the right to be looped "
                            "against, so it was tried once and left"))
    return Settled(outcome=SPENT, attempts=tuple(made), tries=len(made),
                   why=(f"{allowance} attempts spent and it still does not pass; "
                        f"last complaint: {complaints[-1] if complaints else 'none'}"))


# Intention: the examples this episode produced, in the order they happened,
# dropping the ones nothing can be learned from. AN UNWEIGHTED EXAMPLE IS NOT
# KEPT: if the calibration was stale or the check was not believed, the example
# has no honest weight, and training on it at an invented one is how a stale
# scale turns into a trained-in error.
def lessons(settled: Settled) -> list:
    return [one for one in settled.attempts if one.weight > 0.0]


# Intention: what to say when the attempts ran out. Escalation is a REPORT and
# not a retry — the loop has already established that trying again does not
# work, so the useful act is naming what was tried and what it was told.
def escalation(settled: Settled) -> dict:
    return {
        "escalate": settled.outcome == SPENT,
        "tries": settled.tries,
        "complaints": tuple(one.complaint for one in settled.attempts
                            if one.complaint),
        "why": settled.why,
    }
