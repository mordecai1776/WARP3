# WARP3/projects/behemoth_eye/eye/held_small/patterns/grouped_values.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/grouped_values.py
#  Used by   : eye/held_small/patterns/finder.py (one of the base patterns);
#              eye/held_small/patterns/tests/.
#  Uses      : eye/held_small/patterns/{table,sizes}.py; numpy; (stdlib)
#              math.
#  Description:
#    PATTERN: A SET OF GROUPED BASES + DIFFERENCES, AT A POINT OF
#    RESOLUTION - the node level. The table's distinct values, in order, are
#    put into GROUPS of values that lie together: a new group where the next
#    value is further than one step from the last, and a run of values
#    longer than a step cut a step at a time from where the run begins (the
#    groups follow the values; no ruler is laid over them). Each group's
#    BASE is the average of its values, each counted as often as it occurs,
#    taken to the step. Every value is then its group's base and the
#    difference left over - three tables: which group each value is in, the
#    set of grouped bases, the differences. Exact: a value that cannot be
#    kept exactly as base + difference (an infinity; a value far finer than
#    its group's base) is given the group whose base is nought, where the
#    value IS its difference.
#    The step (2 to some power) is not set: the steps worth reading come
#    from the table's own values, and the best is then searched a step at a
#    time on either side.
#    Measured 2026-11-13 on the Eye's kept rows: on single values this
#    gains 3 to 8 percent - values that do not match are not near each other
#    one by one. It earns its place on what the other patterns leave (the
#    places, the which-group tables) and on values of few kinds.
#  User intention (Andrew, 2026-11-13 15:48): "find the average bases to a
#    point of resolution and then measure differences form those bases";
#    15:54: "it should be a set of grouped bases". BUILD_LOG 1611c.
# ============================================================================
"""Pattern: a set of grouped bases + differences at a point of resolution (the node level)."""
from __future__ import annotations

import math

import numpy as np

from .sizes import Sizes
from .table import NUMBERS, VALUES, Table


def groups_of(values: np.ndarray, counts: np.ndarray, step: float) -> tuple:
    """Intention: (which group each of the ordered distinct values is in, each group's base) - see the file's
    description. `values` are in rising order."""
    new_run = np.empty(values.size, dtype=bool)
    new_run[0] = True
    new_run[1:] = (values[1:] - values[:-1]) > step
    run = np.cumsum(new_run) - 1
    cell = np.floor((values - values[new_run][run]) / step)
    edge = np.empty(values.size, dtype=bool)
    edge[0] = True
    edge[1:] = (run[1:] != run[:-1]) | (cell[1:] != cell[:-1])
    group = np.cumsum(edge) - 1
    groups = int(group[-1]) + 1
    average = np.bincount(group, weights=values * counts, minlength=groups) / np.bincount(group, weights=counts, minlength=groups)
    return group, np.rint(average / step) * step


class GroupedValues:
    """Intention: nodes that lie together share a base; what is kept of each is its difference from it."""

    def steps(self, table: Table) -> list:
        """Intention: the points of resolution worth reading for this table - from its own values."""
        if table.kind == VALUES:
            sizes = np.abs(table.rows[np.isfinite(table.rows) & (table.rows != 0)])
            if sizes.size == 0:
                return []
            top = int(math.floor(math.log2(float(np.percentile(sizes, 99))))) + 1
            low = int(math.floor(math.log2(float(np.percentile(sizes, 2))))) - 10
            return list(range(top, low, -2))
        bits = (int(table.rows.max()) - int(table.rows.min())).bit_length()
        return list(range(1, bits)) if bits <= 12 else list(range(2, bits, 2))

    def readings(self, table: Table, sizes: Sizes, clock=None) -> list:
        """Intention: for each step worth reading, a fast reading of what the three tables would take; then the best
        is searched a step at a time on either side, so the point of resolution is settled by the gain."""
        if table.places or table.count == 0:
            return []
        if "grouped readings" in table.read:
            return table.read["grouped readings"]
        read = {}

        def reading(step: int) -> None:
            if step not in read and not (clock is not None and clock.over()):
                read[step] = sum(sizes.in_one_step(made) for made in self.make(table, step))

        for step in self.steps(table):
            reading(step)
        if read:
            best = min(read, key=read.get)
            for near in (best - 1, best + 1):
                reading(near)
        table.read["grouped readings"] = sorted((size, step) for step, size in read.items())
        return table.read["grouped readings"]

    def make(self, table: Table, step: int) -> list:
        """Intention: which group each value is in, the set of grouped bases (as whole numbers of steps), the
        differences - exact."""
        # Intention (BUILD_LOG 1615c): the tables made are NOT kept on the table - every step read would hold three
        # tables the size of the table (measured: the Eye's tags rows, 36 MB, took a look past 6 GB and it was
        # stopped). A step is made again when it is the one chosen.
        size, shape = 2.0 ** int(step), table.rows.shape
        distinct, where, counts = table.distinct()
        if table.kind == VALUES:
            values = distinct.view(np.float32).astype(np.float64)
            fine = np.isfinite(values) & (np.abs(values) < size * 2.0 ** 50)
            group, bases = np.full(values.size, -1, dtype=np.int64), np.zeros(1)
            if fine.any():
                order = np.flatnonzero(fine)[np.argsort(values[fine], kind="stable")]
                group[order], bases = groups_of(values[order], counts[order].astype(np.float64), size)
            bases = np.append(bases, 0.0)
            alone = len(bases) - 1
            group[group < 0] = alone
            difference = (values - bases[group]).astype(np.float32)
            with np.errstate(invalid="ignore", over="ignore"):
                back = np.where(bases[group] == 0, values.astype(np.float32),
                                (bases[group] + difference.astype(np.float64)).astype(np.float32))
            group[back.view(np.uint32) != distinct] = alone   # what would not come back exactly IS its own difference
            difference = np.where(bases[group] == 0, values.astype(np.float32), difference)
            made = [Table(NUMBERS, group[where].reshape(shape), "which group"),
                    Table(NUMBERS, np.rint(bases / size).astype(np.int64).reshape(-1, 1), "the grouped bases"),
                    Table(VALUES, difference[where].reshape(shape), "differences")]
        else:
            group, bases = groups_of(distinct.astype(np.float64), counts.astype(np.float64), size)
            bases = bases.astype(np.int64)
            made = [Table(NUMBERS, group[where].reshape(shape), "which group"),
                    Table(NUMBERS, bases.reshape(-1, 1), "the grouped bases"),
                    Table(NUMBERS, (distinct - bases[group])[where].reshape(shape), "differences")]
        return made

    def back(self, made: list, table: Table, step: int) -> np.ndarray:
        """Intention: the values again from their groups' bases and their differences - the exact reverse of `make`."""
        group, bases, difference = made
        if table.kind == VALUES:
            base = bases.ravel()[group].astype(np.float64) * (2.0 ** int(step))
            with np.errstate(invalid="ignore", over="ignore"):
                return np.where(base == 0, difference, (base + difference.astype(np.float64)).astype(np.float32))
        return bases.ravel()[group] + difference

    def said(self, step: int) -> str:
        """Intention: the step in plain words."""
        return f"A SET OF GROUPED BASES + DIFFERENCES, step 2^{step}"
