# WARP3/warp2/record/cascade.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/cascade.py
#  Used by   : the loop, which fires its triggers through it; anything that
#              wants work to follow work without a loop driving it.
#  Uses      : warp2/record/stop.py (nothing emits under a halt), warp2/settings.py;
#              stdlib dataclasses, math. Owns no path and holds no store.
#  Description:
#    One verb: emit. Causation drives the chain, energy ends it, nothing loops.
#    An action that wants more work emits the next trigger from inside its own
#    body, which re-enters here; when nothing emits, it is over.
#  User intention (Andrew, 2026-08-07):
#    "Change things from a loop based system to a trigger based system." Then,
#    on the first draft: "no there should be no loop just triggers." Then, on
#    the second: "no phases just triggers."
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil, isfinite

from warp2.settings import fraction

# The quiescence boundary. Below this, what remains cannot pay for another
# emission and causation is simply over — which is a valid outcome. WARP's
# poller spun for as long as it was left running on work that could never
# succeed, because "never idle" made idling impossible.
FLOOR = fraction("WARP3_CASCADE_FLOOR", 0.0001, minimum=0.000001)

# What one emission costs. AN ABSOLUTE COST, NOT A FRACTION OF WHAT WAS
# DEPOSITED. It was a fraction in WARP's first draft, which meant a bigger
# reason bought exactly as much work as a small one — energy carried no meaning
# at all. Caught by a test that asked for three items and got two however much
# energy it supplied. A signal that matters twice as much buys twice as much
# work, which is the whole point of a magnitude.
COST = fraction("WARP3_CASCADE_COST", 0.25, minimum=0.0001)


class NotATrigger(ValueError):
    """A name nothing is registered under.

    Intention: a typo that silently emits nothing is a wiring bug that looks
    exactly like a thing that had nothing to do — and this tree has genuinely
    shipped that twice.
    """


def depth_ceiling(energy: float, cost: float) -> int:
    """How deep causation could run before its energy is gone.

    Intention: a safety bound DERIVED from the energy rather than declared
    beside it, so a healthy chain never reaches it and reaching it is a
    finding. It exists only because runaway emission would blow the
    interpreter's stack before the floor stopped it.
    """
    available = _magnitude(energy, "energy")
    spend = _magnitude(cost, "cost")
    if spend <= 0.0:
        raise ValueError("cost must be above zero or the chain cannot terminate")
    return max(1, ceil(available / spend) + 1)


@dataclass(frozen=True)
class Emission:
    """One trigger firing: what ran, what it cost, how deep, and why not.

    Intention: the observer contract. A REFUSED emission and an emission that
    fired nothing are different facts, and depth is what lets a chain be read
    back as the causal tree it actually is.
    """

    sequence: int
    depth: int
    trigger: str
    fired: tuple = ()
    failed: tuple = ()
    admitted: bool = True
    reason: str = "emitted"
    added: float = 0.0
    before: float = 0.0
    spent: float = 0.0
    after: float = 0.0

    @property
    def did_work(self) -> bool:
        """Intention: true when at least one listener ran for this emission."""
        return bool(self.fired)


@dataclass
class Cascade:
    """Fire one trigger. Let what fires decide whether anything follows.

    Intention: the smallest part that owns WHEN work happens — and it owns it
    without driving anything. There is no driver, no pass counter, no queue
    drain, no sleep and no entry ceremony: the call stack is the cascade. The
    only thing this adds to a bare trigger is the energy that guarantees
    causation terminates.
    """

    stop: object = None
    cost: float = float(COST)
    floor: float = float(FLOOR)
    ceiling: int | None = None
    _on: dict = field(default_factory=dict)
    _emissions: list = field(default_factory=list)
    deposited: float = 0.0
    available: float = 0.0
    spent: float = 0.0
    _sequence: int = 0
    _depth: int = 0

    def __post_init__(self) -> None:
        """Intention: check cost and floor are real magnitudes and refuse a zero cost, so the cascade must end."""
        self.cost = _magnitude(self.cost, "cost")
        if self.cost <= 0.0:
            # Intention: a free emission could recurse forever and the floor
            # would never be reached. THE COST IS THE TERMINATION PROOF.
            raise ValueError("cost must be above zero")
        self.floor = _magnitude(self.floor, "floor")

    # -- wiring --------------------------------------------------------------

    def on(self, trigger: str, name: str, run) -> str:
        """Hang one thing on one trigger.

        Intention: the trigger and what follows are declared on the thing
        itself. Automation is wired into the definitions, never bolted on as a
        separate service — WARP's `while session.state == "open":` WAS the
        separate service.
        """
        self._on.setdefault(str(trigger), []).append((str(name), run))
        return f"{trigger}:{name}"

    def registered(self, trigger: str = "") -> dict:
        """What is hung on what.

        Intention: WARP added this after three live runs fired exactly seven
        actions every round while the eighth and ninth never appeared — no
        refusal, no halt, no exception. The session records what it registered,
        so the next run answers it instead of another round of inference.
        """
        if trigger:
            return {trigger: [name for name, _ in self._on.get(str(trigger), ())]}
        return {name: [held for held, _ in rows] for name, rows in sorted(self._on.items())}

    # -- the only verb -------------------------------------------------------

    def emit(self, trigger: str, energy: float = 0.0, **context) -> Emission:
        """Fire one trigger, if causation can still afford it.

        Intention: `energy` is what makes an emission a SIGNAL — a reason the
        system woke, bringing its own fuel. Emissions from inside an action
        bring none, so a chain spends down the reason it started with. Whether
        anything follows is decided by the actions that run; nothing here asks
        for more.
        """
        name = str(trigger).strip()
        if name not in self._on:
            raise NotATrigger(
                f"nothing is hung on {name!r}; known triggers: "
                f"{sorted(self._on) or 'none'}")
        added = _magnitude(energy, "energy")
        if added:
            self.deposited += added
            self.available += added
        self._sequence += 1
        before = self.available

        refusal = self._refusal()
        if refusal:
            # A REFUSED EMISSION IS RECORDED. LIVE FINDING IN WARP: a refusal
            # never reached the controller, so it was never journaled and left
            # no trace anywhere — `on_created` emitted `on_semantic` and then
            # `on_research`, the run's energy bought exactly 16 emissions, and
            # `on_research` was the 17th. Meaning was placed, research was
            # refused, and the record showed only an absence — indistinguishable
            # from research never having been wired at all, which is a bug this
            # tree has genuinely had twice. "Could not afford it" and "did not
            # try" must not look the same.
            emission = Emission(self._sequence, self._depth, name,
                                admitted=False, reason=refusal, added=added,
                                before=before, after=before)
            self._emissions.append(emission)
            return emission

        # Intention: PAY BEFORE FIRING. An action that emits from inside its own
        # body must find the energy already spent, or causation could recurse on
        # credit it never had.
        cost = min(self.available, self.cost)
        self.available -= cost
        self.spent += cost
        self._depth += 1
        try:
            fired, failed = self._fire(name, context)
        finally:
            self._depth -= 1
        emission = Emission(self._sequence, self._depth + 1, name,
                            fired=fired, failed=failed, added=added,
                            before=before, spent=cost, after=self.available)
        self._emissions.append(emission)
        return emission

    # Intention: one thing failing does not stop the others hung on the same
    # trigger. It is recorded against its own name, because a cascade that dies
    # on its first bad listener is a cascade nobody can wire safely.
    def _fire(self, trigger: str, context: dict) -> tuple:
        fired, failed = [], []
        for name, run in tuple(self._on.get(trigger, ())):
            try:
                run(**context)
            except Exception as exc:
                failed.append(f"{name}: {type(exc).__name__}: {exc}")
            else:
                fired.append(name)
        return tuple(fired), tuple(failed)

    def _refusal(self) -> str:
        """Intention: why the next emission may not go ahead (stop raised, energy at the floor, depth ceiling),
        or empty when it may."""
        if self.stop is not None and self.stop.raised():
            return "ALL_STOP is raised"
        if self.quiescent:
            return "remaining energy fell to the floor"
        if self._depth >= self.depth_ceiling():
            return "depth ceiling reached before quiescence"
        return ""

    @property
    def quiescent(self) -> bool:
        """Intention: the termination rule, stated once. Causation is over when
        what remains cannot pay for another emission — and having nothing to do
        is a valid outcome."""
        return self.available <= self.floor

    def depth_ceiling(self) -> int:
        """Intention: one place that answers "how deep at most", derived from
        the energy actually deposited — so a bigger reason is allowed to go
        deeper. The bound scales with the work; it does not cap it."""
        if self.ceiling is not None:
            return int(self.ceiling)
        return depth_ceiling(self.deposited or 1.0, self.cost)

    # -- reading -------------------------------------------------------------

    def report(self) -> dict:
        """Everything that happened, DERIVED from the emissions themselves.

        Intention: never accumulated separately. A second tally of the same
        facts would be a second owner of them, and the two would drift.
        """
        emissions = tuple(self._emissions)
        refused = tuple({"trigger": one.trigger, "depth": one.depth,
                         "reason": one.reason}
                        for one in emissions if not one.admitted)
        return {
            "emissions": len(emissions),
            "fired": sum(len(one.fired) for one in emissions),
            "failed": [note for one in emissions for note in one.failed],
            "deepest": max((one.depth for one in emissions), default=0),
            "deposited": round(self.deposited, 6),
            "spent": round(self.spent, 6),
            "remaining": round(self.available, 6),
            # CONSERVATION AS A LIVE NUMBER. If deposits stop equalling what was
            # spent plus what is held, the account is lying.
            "balance_error": round(abs(self.deposited - (self.spent + self.available)), 9),
            "unaffordable": refused,
            # Intention: an emission that was admitted and fired NOTHING is its
            # own fact — the trigger was affordable and nothing was hung on it
            # that wanted to run. That is not a refusal and not work.
            "idle": sum(1 for one in emissions if one.admitted and not one.did_work),
            "quiescent": self.quiescent,
        }


# Intention: a magnitude, checked once. A boolean is not a magnitude even
# though Python will happily add it, and an infinity is not one either — both
# are how a bound stops bounding.
def _magnitude(value: object, name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a magnitude, not a boolean")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not isfinite(number) or number < 0.0:
        raise ValueError(f"{name} must be a finite number of at least zero")
    return number
