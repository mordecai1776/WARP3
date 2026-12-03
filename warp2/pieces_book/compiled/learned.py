# WARP3/warp2/pieces_book/compiled/learned.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/compiled/learned.py
#  Used by   : warp2/pieces_book/compiled/walking.py.
#  Uses      : warp2/pieces_book/compiled/{keys,table}.py; numba (njit); numpy.
#  Description:
#    WHAT THE BOOK LEARNS, COMPILED. The same steps as state.py's State: how
#    often a way has been right at all (`ways_right`, a row of two counts for
#    each way) and after the last two kinds (`counts`, a table.py table of
#    right and tried), the walk order
#    after the last two kinds - begun from the wider setting's order - and
#    the order kept most trusted first as answers come in. The order is the
#    same as the Python walk's at every step: a whole sort puts ways of the
#    same trust in the order of their places, as Python's sort by
#    (-trust, way) does.
#  User intention (Andrew, 2026-11-20 "do it all" - the pieces book compiled,
#    bit for bit).
# ============================================================================
"""Trust, walk orders and what is learned - state.py as machine code."""
from __future__ import annotations

import numpy as np
from numba import njit

from warp2.pieces_book.compiled.keys import setting, wide
from warp2.pieces_book.compiled.table import FILLED, VALUES, place, taken

# Intention: state.py's EVEN and RESORT - a guess with nothing seen; past this many ways walked the whole order is sorted.
EVEN = 0.5
RESORT = 8


@njit(cache=True)
def trust(ways_right, counts, ctx: int, w: int) -> float:
    """Intention: how often way w has been right after these kinds, from how often it is right at all (State.trust).
    `counts` holds (setting, way) -> counts."""
    base = (ways_right[w, 0] + EVEN) / (ways_right[w, 1] + 1)
    i = place(counts, ctx, w)
    if counts[FILLED][i]:
        return (counts[VALUES][i, 0] + base) / (counts[VALUES][i, 1] + 1)
    return base


@njit(cache=True)
def before(ta: float, wa: int, tb: float, wb: int) -> bool:
    """Intention: whether way a goes before way b - more trusted first, the lower place first when as trusted
    (Python's sort by the key (-trust, way))."""
    return ta > tb or (ta == tb and wa < wb)


@njit(cache=True)
def sort_most_trusted_first(order, ways_right, counts, ctx: int, trusts) -> None:
    """Intention: the order sorted in place by (-trust, way). Each way's trust is worked out once; an order that
    is nearly sorted already (as it is after one field) takes about one pass. Every way's key is its own, so the
    order that comes out is the one Python's sort gives."""
    for i in range(order.size):
        trusts[i] = trust(ways_right, counts, ctx, order[i])
    for i in range(1, order.size):
        w, tw = order[i], trusts[i]
        j = i - 1
        while j >= 0 and before(tw, w, trusts[j], order[j]):
            order[j + 1] = order[j]
            trusts[j + 1] = trusts[j]
            j -= 1
        order[j + 1] = w
        trusts[j + 1] = tw


@njit(cache=True)
def order_for(orders, ways_right, counts, o2: int, o1: int):
    """Intention: the walk order after these kinds, made from the wider setting's when it is new (State.order_for)."""
    ctx = setting(o2, o1)
    if ctx in orders:
        return orders[ctx]
    wider = wide(o1)
    if wider in orders:
        parent = orders[wider]
    else:
        parent = np.arange(ways_right.shape[0])
        sort_most_trusted_first(parent, ways_right, counts, ctx, np.empty(parent.size, dtype=np.float64))
        orders[wider] = parent
    order = parent.copy()
    orders[ctx] = order
    return order


@njit(cache=True)
def learn(orders, ways_right, counts, o2: int, o1: int, walked_ways, walked_right, n: int, trusts) -> None:
    """Intention: each walked way's counts moved by whether it was right, the order kept most trusted first
    (State.learn)."""
    ctx = setting(o2, o1)
    for j in range(n):
        w, r = walked_ways[j], walked_right[j]
        ways_right[w, 0] += r
        ways_right[w, 1] += 1
        i = taken(counts, ctx, w)
        counts[VALUES][i, 0] += r
        counts[VALUES][i, 1] += 1
    order = orders[ctx]
    if n > RESORT:
        sort_most_trusted_first(order, ways_right, counts, ctx, trusts)
        return
    last = order.size - 1
    for j in range(n):
        w, r = walked_ways[j], walked_right[j]
        i = 0
        while order[i] != w:
            i += 1
        tr = trust(ways_right, counts, ctx, w)
        while r and i > 0 and trust(ways_right, counts, ctx, order[i - 1]) < tr:
            order[i - 1], order[i] = order[i], order[i - 1]
            i -= 1
        while not r and i < last and trust(ways_right, counts, ctx, order[i + 1]) > tr:
            order[i + 1], order[i] = order[i], order[i + 1]
            i += 1
