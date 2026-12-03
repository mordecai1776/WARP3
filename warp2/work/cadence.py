# WARP3/warp2/work/cadence.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/cadence.py
#  Used by   : warp2/work/loop.py (which repeating steps get a turn this pass),
#              warp2/work/queue.py (how much an expensive kind of work is worth).
#  Uses      : warp2/record/deadline.py (what a verb has actually COST),
#              warp2/settings.py, warp2/work/side/failures.py (StepFailures —
#              handed in through `minds`, never imported here).
#  Description:
#    How often a repeating thing earns its turn, decided by what it costs. A
#    step that takes ten minutes may not have the machine every minute; a step
#    that takes a second may.
#  User intention (Andrew, 2026-09-11):
#    "adjust what fires by how much time it takes."
#
#    What was there was `number_of % 20` — twice, for two steps that cost
#    nothing like each other. `index_tree` costs about 20 s and training costs
#    ten minutes, and both fired every twentieth pass: one far too rarely, the
#    other so often it took half the machine and finished nothing. A counter
#    cannot know that, because a counter counts passes and the thing that
#    matters is TIME.
#
#    So the rule is a share: a repeating step may have at most this much of the
#    machine's time, and it earns its turn when enough time has passed that
#    running it again would still be inside its share. Nothing is scheduled and
#    nothing is predicted — it is arithmetic on what the step has already cost.
#    A step nobody has measured runs, because the only way to measure it is to
#    let it happen.
#    (BUILD_LOG 2290) A turn the machine had no room for is given back
#    (`give_back`): the step did nothing, so it is not made to wait as if it had.
# ============================================================================
from __future__ import annotations

import time

from warp2.settings import fraction

# The share of the machine's time any ONE repeating step may take. A twentieth
# is the cadence the loop already had for its two periodic steps, kept as the
# default so this changes WHICH step waits and not how busy the machine is.
SHARE = fraction("WARP3_CADENCE_SHARE", 0.05, minimum=0.001)


class Cadence:
    """When each repeating step last ran, and whether it has earned another turn.

    Intention: held in memory and nowhere else. It is about the shape of THIS
    sitting — a step's turn does not carry over a restart, and writing it down
    would be durable state that has to be right for no gain.
    """

    def __init__(self, deadlines=None, share: float = 0.0, shares=None) -> None:
        """Intention: keep the timing record, the default share, any per-step shares, and what each step last took."""
        self.deadlines = deadlines
        self.share = float(share or SHARE)
        # Intention: ONE STEP MAY HAVE ITS OWN SHARE, AND IT MAY MOVE. Andrew:
        # "Most of what it does should be training until it becomes more
        # competent" — so training's share is not a setting, it is a reading of
        # how much the machine is getting refused, and it falls as that falls.
        # A value here may therefore be a number or something that answers with
        # one; see warp2/train/competence.py for the thing that answers.
        self.shares: dict = dict(shares or {})
        self._last: dict = {}
        # Intention: WHAT THE LAST TURN ACTUALLY TOOK, kept here because the
        # timing record needs three runs before it will answer, and a step can
        # do a great deal of damage in three. Its own observation is not as
        # good as the record's — one run is not a measure — but it is a FACT
        # about this step, which is all that is needed to stop asking for
        # another turn one second later.
        self._took: dict = {}
        # Intention (BUILD_LOG 2290): where each step's mark stood before its turn began, so a turn the machine had
        # no room for can be given back (`give_back`).
        self._before: dict = {}
        # Intention: WHAT THE RECORD SAYS ABOUT FAILING. None until a caller
        # hands one in; with none, every rule below is exactly what it was.
        self.failures = None

    def minds(self, failures) -> None:
        """Take the failure streaks into account from now on.

        Intention: handed in, not built here, so the cadence stays arithmetic
        and knows nothing about lanes or files.
        """
        self.failures = failures

    def due(self, verb: str) -> bool:
        """Whether this step may run now.

        Intention: THE FIRST TURN IS ALWAYS FREE. A step that has never run has
        no measured cost, and refusing it until it has one is a rule that can
        never be satisfied.
        """
        last = self._last.get(str(verb))
        if last is None:
            # Intention: FREE ONLY WHILE IT IS NOT FAILING. Measured 2026-09-23:
            # `train_chat` failed nine times running, and because a restart
            # made its first turn free again, every one of the many restarts
            # that night walked straight back into it. A step with a failure
            # streak in the record waits from its last try, as if the sitting
            # had never restarted.
            streak = self._hold(verb) > 1.0
            since = self.failures.since_began(str(verb), time.time()) if streak else None
            if since is None:
                return True
            return since >= self.wait(verb)
        return (time.monotonic() - last) >= self.wait(verb)

    def _hold(self, verb: str) -> float:
        """Intention: how many times longer a failing step waits; 1.0 with no streaks known."""
        if self.failures is None:
            return 1.0
        try:
            return max(1.0, float(self.failures.hold(str(verb))))
        except Exception:
            return 1.0

    def share_for(self, verb: str) -> float:
        """How much of the machine's time this particular step may have.

        Intention: a share that cannot be read falls back to the ordinary one
        rather than raising. This is asked on every pass of the loop, and a
        budget is not allowed to be the thing that stops the run.
        """
        given = self.shares.get(str(verb))
        if given is None:
            return self.share
        try:
            value = float(given() if callable(given) else given)
        except Exception:
            return self.share
        return value if value > 0.0 else self.share

    def wait(self, verb: str) -> float:
        """How long this step must leave between turns, from what it costs.

        Intention: cost divided by share. A ten-minute step at a twentieth of
        the machine waits three hours; a one-second step waits twenty seconds.
        Both are the same sentence about the same fraction, which is why there
        is one rule here and not a number per step.
        """
        seconds = 0.0
        if self.deadlines is not None:
            # Intention (BUILD_LOG 2501; Muse-2873): spaced by what a turn costs NOW. The whole-history mean kept a
            # step whose turn had been cut to eight minutes spaced as if it still took an hour (11.7 h apart).
            reader = getattr(self.deadlines, "recent", None) or self.deadlines.cost
            cost = reader(str(verb))
            # Intention: the record answers only once it has seen this verb
            # three times. A placeholder is not a measurement and is not used.
            if cost.get("basis") == "measured":
                seconds = float(cost["seconds"])
        if not seconds:
            # Intention: FOUND BEFORE IT BIT, 2026-09-11. Falling straight
            # through to "no wait" meant an unmeasured step was free on EVERY
            # pass, not just its first — and `train` had never been measured,
            # because it had never once finished. The step that most needed
            # spacing out was the one guaranteed to have none.
            seconds = float(self._took.get(str(verb), 0.0))
        if not seconds and self.failures is not None:
            # Intention: a step that only ever failed has no measured cost, and
            # after a restart this sitting has not seen it either. What its
            # last failed try took is still a fact about it.
            try:
                seconds = float(self.failures.last_took(str(verb)))
            except Exception:
                seconds = 0.0
        return max(0.0, seconds / self.share_for(verb)) * self._hold(verb)

    def took_its_turn(self, verb: str) -> None:
        """Mark the start of a turn.

        Intention: marked when it STARTS, so a step that never returns is not
        asked for again the moment something else notices it is gone.
        """
        self._before[str(verb)] = self._last.get(str(verb))
        self._last[str(verb)] = time.monotonic()

    def give_back(self, verb: str) -> None:
        """Undo the mark of a turn that never ran.

        Intention (BUILD_LOG 2290): a step refused because the machine had no room for it did none of its work, so
        it has served none of its wait and owes none: its mark goes back to where it stood before the turn, and what
        the refusal took is not kept as what the step costs.
        """
        before = self._before.pop(str(verb), None)
        if before is None:
            self._last.pop(str(verb), None)
        else:
            self._last[str(verb)] = before

    def that_took(self, verb: str) -> float:
        """Mark the end, and remember what it cost.

        Intention: the wait is counted from the START of the last turn, so a
        step that ran for an hour has already served an hour of its own wait —
        what it costs and how long ago it began are the same clock.
        """
        started = self._last.get(str(verb))
        if started is None:
            return 0.0
        spent = max(0.0, time.monotonic() - started)
        self._took[str(verb)] = spent
        return spent

    def last_took(self, verb: str) -> float | None:
        """Intention: what this step's last whole turn took in this sitting; None before it has finished one."""
        took = self._took.get(str(verb))
        return None if took is None else float(took)

    def says(self, verb: str) -> dict:
        """What this step is waiting for, in the words a person would use."""
        last = self._last.get(str(verb))
        waited = 0.0 if last is None else time.monotonic() - last
        wait = self.wait(verb)
        return {"step": str(verb), "waited": round(waited, 1),
                "waits": round(wait, 1), "due": self.due(verb),
                "share": round(self.share_for(verb), 4),
                "failing_hold": round(self._hold(verb), 2),
                "last_took": round(float(self._took.get(str(verb), 0.0)), 1)}


def by_cost(deadlines, kind: str, cost_of_kind: str = "") -> float:
    """How much a kind of work is worth per second it costs.

    Intention: Andrew asked for what fires to be adjusted by how long it takes,
    and CHOOSING is a kind of firing. A queue that sorts on rank alone gives an
    expensive kind the same standing as a cheap one, so the machine can spend a
    whole sitting on the dearest thing it knows how to do and close nothing.

    Returned as a MULTIPLIER on worth rather than a sort of its own, so the
    existing rule — rank lifted by how long a unit has waited — still decides,
    and cost only tilts it. An expensive kind still wins once it has waited
    long enough, which is the same promise the wait already makes.

    1.0 when nothing is measured: an unmeasured kind is neither favoured nor
    punished, because a guess should not move anything.
    """
    if deadlines is None:
        return 1.0
    cost = deadlines.cost(cost_of_kind or f"do_{kind}" or "")
    if cost.get("basis") != "measured":
        return 1.0
    seconds = max(float(cost["seconds"]), 1e-6)
    # Intention: the square root, not the reciprocal. Dividing by cost outright
    # makes a kind that costs a hundred times more worth a hundredth, which is
    # not a tilt, it is an exclusion — and the point is to prefer cheap work
    # while it is equal, not to stop doing dear work.
    return float(1.0 / (seconds ** 0.5))
