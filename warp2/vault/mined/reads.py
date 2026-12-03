# WARP3/warp2/vault/mined/reads.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/reads.py
#  Used by   : warp2/vault/mined/rule.py; tests/.
#  Uses      : (stdlib) itertools.
#  Description:
#    EVERY WAY A NUMBER IS READ FROM THE BOXES. A read has a number of its
#    own; the first three are the three boxes as they are (a place kept
#    before reads as it did). After them, from one row: one box less
#    another (both ways round), two boxes added, all three added, the digits
#    of two boxes joined (both ways round), the digits of all three joined
#    (every order). Then the same between a row and the row after it: a box
#    of this row and a box of the next added, one less the other (both ways
#    round), their digits joined. `of` gives the read's number for a row
#    (and the row after, when there is one), or None when that read gives
#    nothing there (a join of a box below nought, a read that needs the next
#    row at a run's last row). The list is built from the kinds, so adding a
#    kind is one more line in KINDS.
#  User intention (Andrew, 2026-11-20 05:45): "The permutations should include all ways you can
#    combine different options together in different ways and checked against
#    all possible patterns they can be implemented." (2026-11-17 20:09): the
#    numbers given by the other ways of reading the boxes are parts of the
#    map. BUILD_LOG 0600z.
# ============================================================================
"""Every way of reading a number from a row's boxes (and the next row's), each with a number of its own."""
from __future__ import annotations

from itertools import combinations, permutations, product

BOXES = (0, 1, 2)
TEN = 10


def _joined(parts: tuple):
    """Intention: the digits of these numbers one after another as one number; None when one is below nought."""
    out = 0
    for part in parts:
        if part < 0:
            return None
        out = out * TEN ** len(str(part)) + part
    return out


def _one(i):
    """Intention: box i as it is."""
    return lambda row, after: row[i]


def _less(i, j):
    """Intention: box i less box j of the same row."""
    return lambda row, after: row[i] - row[j]


def _added(which):
    """Intention: these boxes of the row added."""
    return lambda row, after: sum(row[i] for i in which)


def _join(which):
    """Intention: these boxes' digits joined in this order."""
    return lambda row, after: _joined(tuple(row[i] for i in which))


def _next_added(i, j):
    """Intention: box i of this row and box j of the next added."""
    return lambda row, after: None if after is None else row[i] + after[j]


def _next_less(i, j, turned):
    """Intention: box i of this row less box j of the next - or the other way round."""
    return lambda row, after: None if after is None else (after[j] - row[i] if turned else row[i] - after[j])


def _next_join(i, j, turned):
    """Intention: the digits of box i of this row and box j of the next joined - or the other way round."""
    return lambda row, after: None if after is None else _joined((after[j], row[i]) if turned else (row[i], after[j]))


# Intention: the kinds of read, in the order their numbers are given out. The three boxes come first and stay first.
KINDS = (
    [_one(i) for i in BOXES]
    + [_less(i, j) for i, j in permutations(BOXES, 2)]
    + [_added(pair) for pair in combinations(BOXES, 2)]
    + [_added(BOXES)]
    + [_join(pair) for pair in permutations(BOXES, 2)]
    + [_join(order) for order in permutations(BOXES, 3)]
    + [_next_added(i, j) for i, j in product(BOXES, BOXES)]
    + [_next_less(i, j, turned) for i, j in product(BOXES, BOXES) for turned in (False, True)]
    + [_next_join(i, j, turned) for i, j in product(BOXES, BOXES) for turned in (False, True)]
)
COUNT = len(KINDS)


def of(read: int, row: tuple, after):
    """Intention: what read `read` gives for this row (and the row after it, or None at a run's end)."""
    return KINDS[read](row, after)
