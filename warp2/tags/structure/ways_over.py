# WARP3/warp2/tags/structure/ways_over.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/ways_over.py
#  Used by   : warp2/tags/structure/made_of.py (the ways a Made reads with);
#              warp2/tags/structure/tests/test_the_ways_are_weighed_and_a_thing_is_its_parts.py.
#  Uses      : warp2/tags/structure/ways.py (Counts).
#  Description:
#    ONE WAY OF SAYING A PART, ONE SMALL CLASS. Each way holds its own counts and answers three things: its
#    chance for a part, its chance for a part whose VALUE has never been met, and what it learns from the part.
#    They are read in order and each is handed what the simpler way before it said (`under`), which it falls
#    back on where it has nothing of its own - so no way can make a part unsayable and a way with nothing to say
#    costs the mixture only its weight.
#    WHY `fresh` IS ITS OWN QUESTION, AND WHY IT MATTERS: a value nobody has seen before has to be named, and
#    for every way that says a VALUE that naming is the whole price. But a way that says the STEP from the last
#    part may have met that step thousands of times - a clock climbing by sevens has a new value every single
#    time and the same step every single time. Before this was separated out, a new value priced every way at
#    the naming and the step way was never allowed to speak; on a stream climbing by sevens that was 28,707 bits
#    where the step way alone would have said it in a few hundred.
#    ADDING A WAY IS ADDING A CLASS. Nothing else changes: the mixture weighs whatever it is given by each way's
#    own record, and a way that is wrong loses its weight and costs almost nothing (measured 2026-12-01: four of
#    seven ways worse than plain, the mixture still level with its best). That is how the Eye enters later.
#  User intention (Andrew, 2026-12-01): the pattern of what came before says what comes next; and his standing
#    rule - the smallest practical classes, modular regardless of performance. BUILD_LOG 2483.
# ============================================================================
"""The ways of saying a part, one small class each, read in order and each falling back on the last."""
from __future__ import annotations

from warp2.tags.structure.ways import Counts


class Plain:
    """Intention: a part against every part ever seen, whatever kind it was - the simplest way there is, and the
    one every other way falls back on in the end."""

    name = "plain"

    def __init__(self) -> None:
        """Intention: nothing seen yet."""
        self.counts = Counts()

    def chance(self, made, kind, part, under: float) -> float:
        """Intention: how often this part has been seen at all."""
        return self.counts.share(None, part, under)

    def fresh(self, made, kind, part, under: float) -> float:
        """Intention: a value never met before has to be named; this way has nothing better to say about it."""
        return under

    def guess(self, made, kind):
        """Intention: the one part this way would put its money on - the commonest part anywhere. A coder has to
        be offered something for every number it writes, and this is what this way offers."""
        return self.counts.best(None)

    def saw(self, made, kind, part) -> None:
        """Intention: one more of this part, anywhere."""
        self.counts.saw(None, part)


class InItsKind:
    """Intention: a part against the parts that have stood in the SAME KIND - the same place of the same form,
    the same field of the same entry. Two parts are comparable exactly where their kinds are the same."""

    name = "in its kind"

    def __init__(self) -> None:
        """Intention: nothing seen yet."""
        self.counts = Counts()

    def chance(self, made, kind, part, under: float) -> float:
        """Intention: how often this part has stood in this kind."""
        return self.counts.share(kind, part, under)

    def fresh(self, made, kind, part, under: float) -> float:
        """Intention: a value never met before is new to this way too."""
        return under

    def guess(self, made, kind):
        """Intention: the commonest part that has stood in this kind."""
        return self.counts.best(kind)

    def saw(self, made, kind, part) -> None:
        """Intention: one more of this part in this kind."""
        self.counts.saw(kind, part)


class AfterItsKindsLast:
    """Intention: a part against what has FOLLOWED this kind's last part before - context of one, which is what
    carried the record's web tags when it was measured."""

    name = "after its kind's last"

    def __init__(self) -> None:
        """Intention: nothing seen yet."""
        self.counts = Counts()

    def chance(self, made, kind, part, under: float) -> float:
        """Intention: how often this part has come after what last stood in this kind. Nothing stood there yet:
        there is no context, so it says what the simpler way said."""
        before = made.last.get(kind)
        return under if before is None else self.counts.share((kind, before), part, under)

    def fresh(self, made, kind, part, under: float) -> float:
        """Intention: a value never met before has never followed anything."""
        return under

    def guess(self, made, kind):
        """Intention: the commonest part that has followed this kind's last part. Nothing stood there yet: this
        way has no guess to offer and says so."""
        before = made.last.get(kind)
        return None if before is None else self.counts.best((kind, before))

    def saw(self, made, kind, part) -> None:
        """Intention: one more of this part after what last stood in this kind - taken BEFORE the last part is
        replaced, which is why Made calls every way's `saw` before it moves `last` on."""
        before = made.last.get(kind)
        if before is not None:
            self.counts.saw((kind, before), part)


class ByItsKindsStep:
    """Intention: a part said as the STEP from what last stood in its kind - Andrew's idea, that the pattern of
    what came before says what comes next.

    Given the last part, the step and the part are one fact said two ways, so a chance on the step is a true
    chance on the part. Where a kind climbs or steps by a habit the step repeats where the value never will, and
    this is the only way here that can say a value nobody has ever seen.
    """

    name = "by its kind's step"

    def __init__(self) -> None:
        """Intention: nothing seen yet."""
        self.counts = Counts()

    def chance(self, made, kind, part, under: float) -> float:
        """Intention: how often this step has been taken in this kind. No step to take - the parts are not plain
        whole numbers, or nothing stood there yet - and it says what the simpler way said."""
        step = made.step(kind, part)
        return under if step is None else self.counts.share(kind, step, under)

    def fresh(self, made, kind, part, under: float) -> float:
        """Intention: THE WHOLE REASON THIS WAY IS HERE. A value new to every other way is not new to this one if
        the step is a step it knows, so it answers exactly as it would for any other part."""
        return self.chance(made, kind, part, under)

    def guess(self, made, kind):
        """Intention: this kind's last part plus the step most often taken in it - the guess that can name a
        value nobody has ever seen, which no other way here can do."""
        before = made.last.get(kind)
        if not isinstance(before, int) or isinstance(before, bool):
            return None
        step = self.counts.best(kind)
        return None if step is None else before + step

    def saw(self, made, kind, part) -> None:
        """Intention: one more of this step in this kind - taken before `last` moves on."""
        step = made.step(kind, part)
        if step is not None:
            self.counts.saw(kind, step)


def all_of() -> tuple:
    """Intention: the ways in the order they fall back - simplest first, each handed what the one before it said.
    One place to add a way, and nothing else changes."""
    return (Plain(), InItsKind(), AfterItsKindsLast(), ByItsKindsStep())
