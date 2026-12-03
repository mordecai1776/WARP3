# WARP3/projects/behemoth_eye/eye/held_small/patterns/sizes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/sizes.py
#  Used by   : eye/held_small/patterns/{same_parts,grouped_values,near_parts,
#              finder}.py; eye/held_small/patterns/tests/.
#  Uses      : eye/held_small/forms.py (_lane_size - the book's own size of
#              a set-grouped lane; lanes_size - form 5), eye/held_small/patterns/{table,
#              own_width}.py; numpy.
#  Description:
#    WHAT A TABLE TAKES, EXACTLY, WITHOUT MAKING ANYTHING. As it is: the
#    least of its plain bytes, its bytes set-grouped lane by lane (the
#    book's form 3, by the book's own measure), and - for whole numbers,
#    the book's lane form (form 5: each byte lane Huffman-coded where that
#    is least - BUILD_LOG 1613c), and - for whole numbers,
#    when asked - each number at the width it needs (own_width.py, a form
#    the book does not have yet; `own_width=False` leaves it out, so a
#    reading "by the book's present forms" is never mixed with one that
#    counts on it). Also what the places of a table of parts take, and a
#    fast reading of what one more step of parts could bring - used only to
#    choose what to try - and (BUILD_LOG 1616c) the same parts counted as
#    they would be kept: the parts as they are, their places one step on.
#  User intention (Andrew, 2026-11-11): "the measure should be judged by
#    time and gain"; "test everything for the best way that can be by
#    evedence before putting it in" - so every size is the size, not a
#    guess. BUILD_LOG 1611c.
# ============================================================================
"""What a table takes as it is, exactly, and what its places take."""
from __future__ import annotations

import numpy as np

from ..forms import _lane_size, lanes_size
from . import own_width
from .table import VALUES, Table

# Intention: what any kept table takes besides its values - its shape, its kind, its least value. A measured small
# thing every table pays, so a step that makes more tables has to gain more than the tables themselves cost.
HEAD = 16


def place_bytes(things: int) -> int:
    """Intention: the bytes one place takes to say which of `things` things stands there."""
    return max(1, (max(1, int(things - 1).bit_length()) + 7) // 8)


class Sizes:
    """Intention: one way of measuring, held by whoever is looking, so every pattern measures the same way."""

    def __init__(self, own_width: bool = True) -> None:
        """Intention: whether whole numbers may be counted at their own width (the form the book does not have yet)."""
        self.own_width = bool(own_width)

    def as_it_is(self, table: Table) -> int:
        """Intention: the least bytes the table takes with no pattern at all - counted once a table."""
        key = ("as it is", self.own_width)
        if key in table.read:
            return table.read[key]
        if table.count == 0:
            table.read[key] = HEAD
            return HEAD
        if table.kind == VALUES:
            raw, width = table.rows.view(np.uint8).reshape(-1, 4), 4
        else:
            width = table.value_bytes()
            raw = (table.rows - table.rows.min()).astype("<u8").view(np.uint8).reshape(-1, 8)[:, :width]
        lanes = 5 + sum(_lane_size(np.bincount(raw[:, lane], minlength=256), table.count) for lane in range(width))
        least = min(table.count * width, lanes)
        if self.own_width and table.kind != VALUES:
            least = min(least, own_width.size(table.rows))
        # Intention (BUILD_LOG 1613c): the book's lane form (form 5, forms.py) - each byte lane kept the least way,
        # Huffman-coded where that is least. What fpzip does with what is left over after a prediction (Lindstrom &
        # Isenburg 2006): the differences from a base are mostly small, so their bytes are skewed, and an entropy
        # code takes them near their information. Whole numbers are counted up from their least, at the width
        # their span needs, as own_width does.
        if table.kind == VALUES:
            least = min(least, lanes_size(table.rows))
        else:
            up = (table.rows - table.rows.min()).astype(np.uint64)
            narrow = {1: np.uint8, 2: np.uint16, 3: np.uint32, 4: np.uint32}.get(width, np.uint64)
            least = min(least, lanes_size(up.astype(narrow)))
        table.read[key] = HEAD + least
        return table.read[key]

    def as_parts(self, table: Table, width: int) -> int:
        """Intention: a fast reading of the table kept as its distinct parts of `width` values and their places -
        the parts as their plain bytes (they may be kept smaller still; that is found when they are tried)."""
        distinct = table.distinct_parts(width)
        return 2 * HEAD + distinct * width * table.value_bytes() + (table.count // width) * place_bytes(distinct)

    def as_parts_and_places(self, table: Table, width: int) -> int:
        """Intention (BUILD_LOG 1616c): the table kept as its distinct parts of `width` values, counted as they would
        be kept - the parts as they are (by the same measure as every table), their places at the least one more step
        takes them. Measured 2026-11-13: counting the parts at their plain bytes and the places as they are read the
        Eye's 768-wide weights at 1.45 MB when the finder made 0.68 MB of them, so a near reading of 1.07 MB was
        tried first and the better path never was; counted this way, the Eye's tags rows went from 8.99 MB in 300 s
        to 5.80 MB in 104 s (state/research_evidence/20261113/finder_readings_trials.txt)."""
        parts, places = table.parts_and_places(width)
        return self.as_it_is(parts) + self.in_one_step(places)

    def in_one_step(self, table: Table) -> int:
        """Intention: a fast reading of the least the table can take in ONE more step - as it is, or as parts of any
        size that cuts it evenly. Used only to choose what to try; what is kept is always measured in full."""
        key = ("one step", self.own_width)
        if key not in table.read:
            table.read[key] = min([self.as_it_is(table)] + [self.as_parts(table, w) for w in table.cuts()])
        return table.read[key]
