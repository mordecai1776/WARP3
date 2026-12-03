# WARP3/projects/behemoth_eye/eye/held_small/patterns/finder.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/finder.py
#  Used by   : eye/held_small/patterns/tests/ (next: eye/held_small/epochs.py,
#              when the epochs keep what is found; a step of the warp that
#              looks over what is already kept).
#  Uses      : eye/held_small/patterns/{table,sizes,found,same_parts,
#              grouped_values,near_parts}.py; (stdlib) time.
#  Description:
#    THE FINDER. Given a table and a SET of patterns, it finds the least way
#    to keep the table: each pattern gives fast readings of what it could
#    bring; the readings are tried best first, and only while a reading is
#    below the least found so far; a pattern that is tried makes its own
#    tables, and each of those is found the same way again. So the search
#    goes on exactly as long as a further step gains, and ends of its own
#    accord where none does - no depth, no count of tries is set. The one
#    thing whoever calls it may set is TIME (`Clock`): when the time given is
#    used, what is found so far stands.
#    The set of patterns is handed in. `base_patterns()` is the base to start
#    from; a pattern found for one kind of thing is one more small class with
#    the same four methods (readings, make, back, said), added to the set.
#  User intention (Andrew, 2026-11-13 15:48): "do it all over again until
#    there is no more gain form the system"; 16:45: "the method is just the
#    base we will start with. There should be more we can use but they will
#    probably be individual for most things ... At some point we will have
#    looking for them built into the warp." BUILD_LOG 1611c.
# ============================================================================
"""The finder: the least way to keep a table, by a set of patterns, tried again on their own tables until nothing gains."""
from __future__ import annotations

import time

from .found import Found
from .sizes import Sizes
from .table import Table


class Clock:
    """Intention: the time a look may take, set by whoever asks for it - the only bound on a look besides the gain."""

    def __init__(self, seconds: float | None = None) -> None:
        """Intention: `seconds` None is as long as the gain lasts."""
        self.ends = None if seconds is None else time.perf_counter() + float(seconds)

    def over(self) -> bool:
        """Intention: whether the time given is used."""
        return self.ends is not None and time.perf_counter() >= self.ends


def base_patterns() -> list:
    """Intention: the base set (Andrew, 2026-11-13: "the method is just the base we will start with") - the same
    part in many places; a set of grouped bases + differences at a point of resolution; each part from a near part."""
    from .grouped_values import GroupedValues
    from .near_parts import NearParts
    from .same_parts import SameParts
    return [SameParts(), GroupedValues(), NearParts()]


class PatternFinder:
    """Intention: one look - a set of patterns, one way of measuring, one clock."""

    def __init__(self, patterns: list | None = None, own_width: bool = True, seconds: float | None = None) -> None:
        """Intention: `patterns` is the set to look with (the base set when none is given)."""
        self.patterns = list(patterns) if patterns is not None else base_patterns()
        self.sizes = Sizes(own_width)
        self.clock = Clock(seconds)

    def find(self, table: Table) -> Found:
        """Intention: how the table is best kept - as it is, or by the pattern (and its tables found the same way
        again) that takes least."""
        as_it_is = self.sizes.as_it_is(table)
        best = Found(table, as_it_is, as_it_is)
        readings = []
        for pattern in self.patterns:
            if self.clock.over():
                break
            readings.extend((size, at, pattern, how) for at, (size, how) in enumerate(pattern.readings(table, self.sizes, self.clock)))
        for size, _at, pattern, how in sorted(readings, key=lambda reading: (reading[0], self.patterns.index(reading[2]), reading[1])):
            if size >= best.size or self.clock.over():
                break                       # no reading left is below the least found: a further step gains nothing
            kept = [self.find(made) for made in pattern.make(table, how)]
            total = sum(found.size for found in kept)
            if total < best.size:
                best = Found(table, total, as_it_is, pattern, how, kept)
        return best
