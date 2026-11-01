# WARP2/warp2/store/helped.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/helped.py
#  Used by   : warp2/work/loop.py (after each unit is settled, every tag that
#              brought something into its context is credited),
#              warp2/store/context.py (a tag that has helped brings a little
#              more; one that has hurt, a little less), warp2/run.py (`helped`).
#  Uses      : warp2/store/store.py (the record is ordinary facts on the tag
#              itself), warp2/settings.py; stdlib math.
#  Description:
#    Whether a tag helped when it was used. Each time a tag (a term in the
#    tag network) brings facts into a unit's context, the unit's outcome is
#    folded into that tag's record for that kind of work, weighted by how
#    much of the context it brought. How much it helped is how much better
#    work went with it than that kind of work goes on the whole.
#  User intention (Andrew, 2026-09-18):
#    "in the tag system ... a thing that tells how much or if something
#    helped if used for something in the kg so we have a record of that in
#    there to do things with."
# ============================================================================
from __future__ import annotations

import math

from warp2.settings import fraction

# Intention: the same easing the tag network's readings use — trust a new
# number at first, the accumulated picture later, and never freeze.
MAX_ALPHA = fraction("WARP2_HELPED_MAX_ALPHA", 0.5, minimum=0.01)
MIN_ALPHA = fraction("WARP2_HELPED_MIN_ALPHA", 0.05, minimum=0.001)
# Intention: how many uses a record needs before its lift is believed at
# half strength — the calibration's and tag network's prior of three.
PRIOR = fraction("WARP2_HELPED_PRIOR", 3.0, minimum=0.0)

# Intention: the one subject that holds how each kind of work goes overall,
# which every tag's record is compared against.
ALL = "helped:all"


def _outcome_attr(kind: str) -> str:
    """Intention: the outcome record for one kind of work."""
    return f"helped:{kind or 'any'}"


def _uses_attr(kind: str) -> str:
    """Intention: how much use stands behind that record."""
    return f"helped_uses:{kind or 'any'}"


class Helped:
    """The record of how work went when each tag was part of it."""

    def __init__(self, store) -> None:
        """Intention: nothing held here; the record is the store's."""
        self.store = store

    # -- reading -------------------------------------------------------------

    def outcome(self, thing: str, kind: str) -> tuple:
        """(average outcome 0..1000, uses) for this thing on this kind, (0, 0.0) if none."""
        return (self._number(thing, _outcome_attr(kind)), self._number(thing, _uses_attr(kind)))

    def lift(self, thing: str, kind: str) -> int:
        """How much better work went with this thing than without, -1000..1000.

        Intention: the answer to "did it help". Compared with how that kind of
        work goes overall, so a tag is not praised for being used on easy work.
        It is pulled toward 0 while there are few uses, so a single lucky unit
        does not make a tag look like it always helps.
        """
        mean, uses = self.outcome(thing, kind)
        if uses <= 0:
            return 0
        base, _ = self.outcome(ALL, kind)
        return int(round((mean - base) * uses / (uses + float(PRIOR))))

    def factor(self, thing: str, kind: str) -> float:
        """Intention: a multiplier for how much weight it gets: 0.5 .. 2, smoothly, 1 when unknown."""
        return math.pow(2.0, self.lift(thing, kind) / 1000.0)

    def says(self, thing: str, kind: str) -> dict:
        """Intention: the numbers a person reads."""
        mean, uses = self.outcome(thing, kind)
        return {"thing": thing, "kind": kind, "outcome": round(mean), "uses": round(uses, 2),
                "lift": self.lift(thing, kind)}

    def report(self, kind: str = "") -> list:
        """Every tag with a record, most helpful first; one kind or all.

        Intention: the record read as a list a person can act on — which tags
        pull work up, which drag it down, and how much use stands behind each.
        """
        rows = []
        for thing, attr in self.store.attributed_like("helped:"):
            if thing == ALL:
                continue
            its_kind = attr.split(":", 1)[1]
            if kind and its_kind != kind:
                continue
            rows.append(self.says(thing, its_kind))
        return sorted(rows, key=lambda r: (-r["lift"], -r["uses"], r["thing"]))

    # -- recording -----------------------------------------------------------

    def unit(self, kind: str, passed: bool, shares: dict) -> list:
        """Fold one settled unit into the record: the overall one, and each tag's.

        Intention: `shares` is each tag's part of the context it helped build
        (0..1). A tag that brought most of the context moves most; one that
        brought one line moves a little. Smooth, never a cut-off.
        """
        score = 1000.0 if passed else 0.0
        self._fold(ALL, kind, score, 1.0)
        top = max(shares.values(), default=0.0)
        return [self._fold(thing, kind, score, share / top)
                for thing, share in sorted(shares.items()) if top > 0 and share > 0]

    def _fold(self, thing: str, kind: str, score: float, weight: float) -> dict:
        """Intention: one running average moved by one weighted use."""
        mean, uses = self.outcome(thing, kind)
        uses += weight
        alpha = min(float(MAX_ALPHA), max(2.0 / (uses + 1.0), float(MIN_ALPHA))) * weight
        mean = (1 - alpha) * mean + alpha * score if uses > weight else score
        self.store.assert_fact(thing, "has", attr=_outcome_attr(kind), value=str(round(mean, 1)))
        self.store.assert_fact(thing, "has", attr=_uses_attr(kind), value=str(round(uses, 3)))
        return {"thing": thing, "outcome": round(mean), "uses": round(uses, 2)}

    def _number(self, thing: str, attr: str) -> float:
        """Intention: a recorded number, or 0 when there is none."""
        facts = self.store.current(subject=thing, attr=attr)
        try:
            return float(facts[0]["value"]) if facts else 0.0
        except (TypeError, ValueError):
            return 0.0


def shares_of(items) -> dict:
    """Each tag's share of the context it brought in, from the slice's own items.

    Intention: read from the `via` every item carries, so the credit goes
    exactly where the context came from — nothing is re-derived.
    """
    brought: dict = {}
    for item in items or ():
        via = str(item.get("via") or "")
        if via:
            brought[via] = brought.get(via, 0.0) + float(item.get("weight") or 0.0)
    total = sum(brought.values())
    return {via: w / total for via, w in brought.items()} if total > 0 else {}
