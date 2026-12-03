# WARP3/projects/behemoth_eye/eye/held_small/patterns/near_parts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/near_parts.py
#  Used by   : eye/held_small/patterns/finder.py (one of the base patterns);
#              eye/held_small/patterns/tests/.
#  Uses      : eye/held_small/patterns/{table,sizes,ordered,lines}.py; numpy;
#              (stdlib) time.
#  Description:
#    PATTERN: EACH PART FROM A NEAR PART AS ITS BASE - the cluster level.
#    The table's rows are the parts. For every part the near part that
#    leaves the smallest difference to keep is looked for (lines.py), and
#    the part is kept as that difference - in the value's own last places,
#    so it is exact and mostly nought or small. A part takes a base ONLY
#    when its difference is smaller to keep than the part itself, so a round
#    that would gain nothing takes no bases. A part leans only on a part
#    BEFORE it in the table, so the bases can always be made whole first;
#    how many bases deep a part ends up is whatever the parts themselves
#    give. Three tables: the parts that stand as bases (the same kind of
#    table - the finder tries them again), which part each other part leans
#    on, and the differences. Its reading counts those three tables as they
#    would be kept, by the same measure as every table (BUILD_LOG 1617c).
#    Nothing in the looking is set: a line is followed further along for as
#    long as looking one place further gains, and a source of lines is asked
#    for another line for as long as its last line gained at least as fast as
#    the whole look has so far. Only the clock of whoever asked can end it
#    sooner.
#    MEASURED 2026-11-13 on the Eye's kept rows (212,459 distinct parts of
#    64): tags half 34.8 MB -> 3.3 MB, look half 17.1 MB -> 12.5 MB; a part
#    is 4 to 7 bases deep in the middle, 20 at the deepest; every part is
#    whole again a level at a time in well under a second. ALSO MEASURED,
#    and why this is how the pattern is built:
#      - the base as the AVERAGE of a group took more than one of the
#        group's own parts in every group (look 6.99 MB against 5.42 MB;
#        tags 2.81 against 2.33): no part is nought away from an average,
#        and the average has to be kept as well;
#      - the base as the commonest value at each place: about the same as
#        one of the group's own parts (better in 1 group in 12 at most);
#      - bases ONE STEP DEEP (a part leaning only on a base that stands
#        whole) took far more on the tags half (13.0 MB against 3.3 MB),
#        whose parts differ from each other by a few values at a time;
#      - a second round (differences from near differences) gained nothing.
#  User intention (Andrew, 2026-11-13 15:48): "find the average bases to a
#    point of resolution and then measure differences form those bases ...
#    Both at the node levels and in clusters"; 15:54: "it should be a set of
#    grouped bases". The measures above are for him to weigh: the set of
#    bases here is the parts themselves. BUILD_LOG 1611c.
# ============================================================================
"""Pattern: each part from a near part as its base (the cluster level) - bases, which base, differences."""
from __future__ import annotations

import time

import numpy as np

from . import lines
from .ordered import ordered, unordered
from .sizes import Sizes, place_bytes
from .table import NUMBERS, VALUES, Table

# Intention: how many values are worked on at once while differences are measured - the size of a working piece (as
# eye/held_small/forms.py COUNTED_AT_ONCE), not a limit on anything: the result is the same whatever the piece.
WORKED_AT_ONCE = 1 << 20


def zig(differences: np.ndarray) -> np.ndarray:
    """Intention: a difference as a whole number from nought up - small either way stays small."""
    return (differences << 1) ^ (differences >> 63)


def zag(kept: np.ndarray) -> np.ndarray:
    """Intention: the exact reverse of `zig`."""
    return (kept >> 1) ^ -(kept & 1)


def kept_bytes(up: np.ndarray, full: int) -> np.ndarray:
    """Intention: for each row of whole numbers (nought and up), the bytes its values take each at its own width -
    none, one, two, or `full` (own_width.py)."""
    return ((up > 0).astype(np.int64) + (up >= 1 << 8) + (up >= 1 << 16) * (full - 2)).sum(axis=1)


class NearParts:
    """Intention: clusters that nearly match - each kept as its small difference from one of the others."""

    def numbers(self, table: Table) -> np.ndarray:
        """Intention: the table's rows as whole numbers a difference can be taken of exactly."""
        return ordered(table.rows) if table.kind == VALUES else table.rows

    def _own(self, table: Table, numbers: np.ndarray, full: int) -> np.ndarray:
        """Intention: what each part takes kept as itself - a float value its four bytes; a whole number its own
        width, counted up from the table's least."""
        if table.kind == VALUES:
            return np.full(len(numbers), 4 * numbers.shape[1], dtype=np.int64)
        return kept_bytes((numbers - numbers.min()).astype(np.uint64), full)

    def _look(self, line: np.ndarray, apart: int, numbers, best, base, full: int, place: int) -> int:
        """Intention: every part measured against the part `apart` places along the line; the later of the two (in
        the table) takes the earlier as its base when that leaves less to keep than what it has. The bytes gained."""
        first, second = line[:-apart], line[apart:]
        child, parent = np.maximum(first, second), np.minimum(first, second)
        gained, rows_at_once = 0, max(1, WORKED_AT_ONCE // numbers.shape[1])
        for at in range(0, child.size, rows_at_once):
            c, p = child[at:at + rows_at_once], parent[at:at + rows_at_once]
            cost = kept_bytes(zig(numbers[c] - numbers[p]).astype(np.uint64), full) + place
            better = cost < best[c]
            if better.any():
                order = np.argsort(cost[better], kind="stable")[::-1]   # a part met twice keeps the smaller
                c, p, cost = c[better][order], p[better][order], cost[better][order]
                last = np.ones(c.size, dtype=bool)
                last[np.unique(c, return_index=True)[1]] = False        # ... so only its smallest counts as gained
                keep = np.zeros(c.size, dtype=bool)
                keep[c.size - 1 - np.unique(c[::-1], return_index=True)[1]] = True
                gained += int((best[c[keep]] - cost[keep]).sum())
                best[c], base[c] = cost, p
        return gained

    def _near(self, table: Table, sizes: Sizes, clock) -> tuple:
        """Intention: for every part, the row of its base (or -1: it stands as a base) and what it takes - found
        once a table. A line is followed while looking one place further gains; a source of lines is asked again
        while its last line gained."""
        if "near" in table.read:
            return table.read["near"]
        numbers = self.numbers(table)
        rows, columns = numbers.shape
        full = max(3, table.value_bytes())
        place = place_bytes(rows)
        best = self._own(table, numbers, full).copy()
        base = np.full(rows, -1, dtype=np.int64)
        weighed = lines.pressed(table.rows)
        sources = [lines.weighings(weighed)]
        cuts = [w for w in table.cuts() if 1 < w < columns]
        if cuts:
            piece = min(cuts, key=lambda w: sizes.as_parts(table, w))    # the piece size at which the parts repeat most
            sources.append(lines.pieces(table.marks(), weighed, piece))
        over = (lambda: clock.over()) if clock is not None else (lambda: False)
        began, gained_in_all = time.perf_counter(), 0
        while sources and not over():
            for source in list(sources):
                line_began = time.perf_counter()
                line = next(source, None)
                gained, apart = 0, 1
                while line is not None and apart < rows and not over():
                    step_began = time.perf_counter()
                    now = self._look(line, apart, numbers, best, base, full, place)
                    gained, apart = gained + now, apart + 1
                    # Intention: one place further along is looked at only while the last place gained at least as
                    # fast as this line has so far - the same rule as for lines, so the reach along a line is the
                    # table's own (measured: on 40,000 parts of 34 a fixed "while anything gains" reached far along
                    # every line for a few bytes a step, and one reading took 29 s).
                    if now == 0 or now / max(1e-9, time.perf_counter() - step_began) < \
                            gained / max(1e-9, time.perf_counter() - line_began):
                        break
                gained_in_all += gained
                # Intention (judged by time and gain): a source is asked for another line only while its last line
                # gained at least as fast as the whole look has gained so far - once a line gains more slowly than
                # the average, the looking is past its best, and the time is better given to the next step. Nothing
                # is set: the rate is the table's own. (Measured 2026-11-13: on 117,647 parts of 34 every new line
                # kept finding a little more, and the look used all the time it was given.)
                rate_now = gained / max(1e-9, time.perf_counter() - line_began)
                rate_so_far = gained_in_all / max(1e-9, time.perf_counter() - began)
                if gained == 0 or rate_now < rate_so_far:
                    sources.remove(source)
        table.read["near"] = (base, best)
        return table.read["near"]

    def readings(self, table: Table, sizes: Sizes, clock=None) -> list:
        """Intention: a reading of the table kept as bases, which base, and differences - or nothing to read when the
        table is of places, has one column, or no part gains from a base. (BUILD_LOG 1617c) The three tables are counted
        as they would be kept, each at the least one more step takes it - the way the grouped bases and the same parts
        (1616c) are read - not by the look's own byte counts, so the finder weighs every path by one measure.
        Measured 2026-11-13: the Eye's look half, kept as it is by every reading before, 13.94 -> 13.02 MB; 34x34
        weights 6.36 -> 5.95 MB (26 -> 54 s); the tags rows 5.80 MB in 104 s -> 5.78 MB in 79 s."""
        if table.places or table.rows.shape[1] < 2 or table.rows.shape[0] < 2:
            return []
        base, _ = self._near(table, sizes, clock)
        if not (base >= 0).any():
            return []
        return [(sum(sizes.in_one_step(made) for made in self.make(table)), None)]

    def make(self, table: Table, how=None) -> list:
        """Intention: the parts that stand as bases, which part each part leans on (-1: it stands), the differences
        of those that lean - exact."""
        base, _ = table.read["near"]
        leans = base >= 0
        numbers = self.numbers(table)
        return [Table(table.kind, table.rows[~leans], "the parts that stand as bases"),
                Table(NUMBERS, base.reshape(-1, 1), "which part each leans on", places=True),
                Table(NUMBERS, zig(numbers[leans] - numbers[base[leans]]), "differences from the base")]

    def back(self, made: list, table: Table, how=None) -> np.ndarray:
        """Intention: every part whole again - the bases first, then a level at a time every part whose base is
        whole. The exact reverse of `make`."""
        stand, which, kept = made
        base = which.ravel()
        whole = base < 0
        out = np.zeros((base.size, kept.shape[1] if kept.size else stand.shape[1]), dtype=np.int64)
        out[whole] = ordered(stand) if table.kind == VALUES else stand
        differences = zag(kept)
        row_of = np.full(base.size, -1, dtype=np.int64)
        row_of[~whole] = np.arange(int((~whole).sum()))
        while not whole.all():
            ready = np.flatnonzero(~whole & whole[np.where(base >= 0, base, 0)])
            if ready.size == 0:
                raise ValueError("a part leans on a part that is never made whole")   # cannot be: a base is before
            out[ready] = out[base[ready]] + differences[row_of[ready]]
            whole[ready] = True
        return unordered(out) if table.kind == VALUES else out

    def said(self, how=None) -> str:
        """Intention: the step in plain words."""
        return "EACH PART FROM A NEAR PART AS ITS BASE"
