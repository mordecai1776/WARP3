# WARP2/projects/master/selector.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/selector.py
#  Used by   : projects/master/tests/test_selector.py; later, the master's
#              nest, which is asked by this which capacity to serve a concept
#              at.
#  Uses      : stdlib only (dataclasses). NOTHING from warp2. The uncertainty
#              mechanic is adopted from the eye's DiscoveryFront, deliberately
#              unchanged in shape.
#  Description:
#    Per-concept uncertainty as a running average; a persistence streak; a
#    reservation the governed stage may commit or refuse — and what it commits
#    is WHICH SLICE, so being wrong costs nothing and can be taken back.
#  User intention (Andrew, 2026-08-31):
#    "only be given room to grow in small amounts when it has been reasonably
#    proven impossible to learn said thing with the amount it has." That proof
#    is far easier to make honestly when the consequence of being wrong is
#    reversible, which is why the commit is a selection and not surgery.
# ============================================================================
"""Which capacity a concept is served at, and the control arm that judges it.

The mechanic is the eye's: uncertainty tracked as a running magnitude rather
than a count of bad answers, so a concept becomes a candidate along a curve
instead of by tripping a switch, and the front only ever RESERVES — a separate
governed stage commits.

What is new here is the honesty requirement. Growth triggered by a learned
signal has no measured result above toy scale, so every decision this makes is
recorded beside what a fixed schedule would have chosen. If the trigger cannot
beat the schedule, it has not earned its complexity, and the record will say so.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# How much of a new reading is taken into the running average. A gradient, not
# a switch: at 0.25 a concept's history still dominates a single bad answer,
# and four consistent readings move it most of the way.
ALPHA = 0.25

# The uncertainty at or above which a concept is a candidate for more capacity.
UNCERTAIN = 0.65

# How many consecutive readings above that line before anything is reserved.
# THE HYSTERESIS IS THE POINT: one bad answer is noise, and a trigger with no
# persistence requirement thrashes. Every measured growth trigger that works
# has a two-condition or debouncing structure like this.
PERSISTENCE = 3

# How many consecutive readings BELOW the line before a concept is handed back
# down a slice. Longer than the way up, on purpose: a concept that has just
# been given room should not lose it to a lucky streak, and this is the
# maturity threshold that stops a grow/shrink cycle from oscillating.
SETTLED = 8

# The slices, smallest first. Indices rather than sizes, because what a slice
# costs is the nest's business and what it is FOR is this file's.
SLICES = (0, 1, 2, 3)

# The control arm: what a fixed schedule would choose, as the number of
# observations at which it steps up. Precomputed and blind to the readings,
# because that is exactly what makes it a control.
SCHEDULE_AT = (0, 64, 256, 1024)


@dataclass(frozen=True)
class Reservation:
    """A concept the front says needs more room. Nothing has been committed."""

    concept: str
    from_slice: int
    to_slice: int
    uncertainty: float
    observations: int
    streak: int


@dataclass
class Watch:
    """What is known about one concept's difficulty so far."""

    concept: str
    ema: float = 0.0
    observations: int = 0
    high_streak: int = 0
    low_streak: int = 0
    slice_index: int = 0
    seeded: bool = False


@dataclass
class Selector:
    """The front: it notices and reserves; it never commits.

    Intention: the split is the safeguard. Detection must not be able to grow
    the thing it is detecting on, so the code that sees the need and the code
    that acts on it are different objects with different entry points.
    """

    watches: dict = field(default_factory=dict)
    committed: list = field(default_factory=list)
    refused: list = field(default_factory=list)

    # Intention: one reading about one concept. Returns a reservation when the
    # concept has been uncertain for long enough, and None otherwise — a
    # reservation is a proposal and this is the only thing that makes one.
    def observe(self, concept: str, uncertainty: float):
        watch = self.watches.setdefault(str(concept), Watch(concept=str(concept)))
        reading = min(1.0, max(0.0, float(uncertainty)))
        watch.ema = reading if not watch.seeded else (
            ALPHA * reading + (1.0 - ALPHA) * watch.ema)
        watch.seeded = True
        watch.observations += 1
        if watch.ema >= UNCERTAIN:
            watch.high_streak += 1
            watch.low_streak = 0
        else:
            watch.low_streak += 1
            watch.high_streak = 0
        if watch.high_streak < PERSISTENCE:
            return None
        if watch.slice_index >= SLICES[-1]:
            return None
        return Reservation(concept=watch.concept, from_slice=watch.slice_index,
                           to_slice=watch.slice_index + 1,
                           uncertainty=round(watch.ema, 6),
                           observations=watch.observations,
                           streak=watch.high_streak)

    # Intention: THE GOVERNED COMMIT, and it is reversible by construction —
    # what changes is which slice serves this concept, not the weights. A wrong
    # decision here costs the difference in compute until the next reading, and
    # nothing else.
    def commit(self, reservation: Reservation) -> bool:
        watch = self.watches.get(reservation.concept)
        if watch is None or watch.slice_index != reservation.from_slice:
            self.refused.append(reservation)
            return False
        watch.slice_index = reservation.to_slice
        watch.high_streak = 0
        watch.low_streak = 0
        self.committed.append(reservation)
        return True

    # Intention: hand the room back when it stops being needed. Growth-only is
    # how a network ends up carrying dead capacity forever; and the reason this
    # is safe to do is the same reason the commit was safe — it is a selection.
    def release(self, concept: str) -> bool:
        watch = self.watches.get(str(concept))
        if watch is None or watch.slice_index <= SLICES[0]:
            return False
        if watch.low_streak < SETTLED:
            return False
        watch.slice_index -= 1
        watch.low_streak = 0
        return True

    # Intention: which slice serves this concept right now. Asked rather than
    # remembered by the caller, so there is one answer and it is here.
    def slice_for(self, concept: str) -> int:
        watch = self.watches.get(str(concept))
        return watch.slice_index if watch else SLICES[0]


# Intention: THE CONTROL ARM. What a fixed schedule — blind to every reading —
# would have chosen for a concept with this many observations. Growth triggered
# by a learned signal has no measured result above toy scale, so the honest
# thing is to record the alternative beside every decision rather than to
# assume the clever one is better.
def scheduled_slice(observations: int) -> int:
    seen = max(0, int(observations))
    chosen = SLICES[0]
    for index, threshold in zip(SLICES, SCHEDULE_AT):
        if seen >= threshold:
            chosen = index
    return chosen


# Intention: the trigger and the schedule side by side, per concept, so the
# question "is this earning its complexity" is answerable from the record
# rather than from an opinion. `agrees` is not the goal — a trigger that always
# agrees is a schedule with extra steps, and one that always differs is
# probably wrong. What matters is that the difference is visible.
def against_the_schedule(selector: Selector) -> list:
    rows = []
    for concept in sorted(selector.watches):
        watch = selector.watches[concept]
        planned = scheduled_slice(watch.observations)
        rows.append({
            "concept": concept,
            "chosen": watch.slice_index,
            "scheduled": planned,
            "agrees": watch.slice_index == planned,
            "observations": watch.observations,
            "uncertainty": round(watch.ema, 6),
        })
    return rows


# Intention: the one-line reading of the control arm, because a table nobody
# summarises is a table nobody checks. Says how often the trigger and the
# schedule differed and in which direction, which is what tells a person
# whether the trigger is doing anything at all.
def standing(selector: Selector) -> dict:
    rows = against_the_schedule(selector)
    if not rows:
        return {"concepts": 0, "agrees": 0, "ahead": 0, "behind": 0,
                "why": "nothing has been observed yet"}
    ahead = sum(1 for row in rows if row["chosen"] > row["scheduled"])
    behind = sum(1 for row in rows if row["chosen"] < row["scheduled"])
    agrees = sum(1 for row in rows if row["agrees"])
    return {
        "concepts": len(rows), "agrees": agrees, "ahead": ahead, "behind": behind,
        "why": (f"{agrees} of {len(rows)} match a fixed schedule; the trigger "
                f"went higher on {ahead} and lower on {behind}"),
    }
