# WARP3/warp2/pieces_book/state.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/state.py
#  Used by   : warp2/pieces_book/{numbers,walk,kept,run}.py; tests/.
#  Uses      : warp2/pieces_book/guess.py.
#  Description:
#    WHAT A WRITER AND A READER BOTH HOLD WHILE A FOLDER'S FILES GO BY - THE
#    BOOK'S LEARNED PART. The ways in the order they entered the book; how
#    often each has been right, overall and after each pair of kinds of field;
#    for each such pair the order the ways are walked in (most trusted first,
#    kept in order as counts change); the yes/no guesser; the kinds of the last
#    two fields; the last size of each named kind. It carries from one file to
#    the next, so a later file starts with what the earlier ones taught.
#  User intention (Andrew, 2026-11-18 16:03): "have it mine a little each run and a little
#    each time it saves something ... keep track of what holds what fields or
#    parts of combinations of fields". (02:41): "cover as much of the
#    permutation space that we can at the start because we don't know what
#    will pay off." BUILD_LOG 1640p.
# ============================================================================
"""The book's learned part: ways, how often each was right where, and the order they are walked in."""
from __future__ import annotations

from warp2.pieces_book.guess import EVEN, Guess

# Intention: no field yet (a kind no way and no named way has).
START = -9
# Intention: past this many ways walked the whole order is put right at once; under it each walked way is moved.
# Only pace - the order that results is the same kind of order either way, and both sides do the same.
RESORT = 8


class State:
    """Intention: everything learned that the walk reads; the same on the writing and the reading side."""

    def __init__(self, named: tuple) -> None:
        """Intention: an empty book; `named` are the numbers of the named ways (their last sizes are kept)."""
        self.ways: list = []
        self.glob: list = []
        self.cnt: dict = {}
        self.order: dict = {}
        self.guess = Guess()
        self.o1 = self.o2 = START
        self.last_size = {k: 0 for k in named}

    def add_ways(self, descs: list) -> None:
        """Intention: new ways go on the end of the book and of every walk order; known ones stay where they are."""
        for d in descs:
            if d not in self.ways:
                self.ways.append(d)
                self.glob.append([0, 0])
                for order in self.order.values():
                    order.append(len(self.ways) - 1)

    def trust(self, ctx, w: int) -> float:
        """Intention: how often way w has been right after these kinds, starting from how often it is right at all."""
        g = self.glob[w]
        base = (g[0] + EVEN) / (g[1] + 1)
        row = self.cnt.get((ctx, w))
        return (row[0] + base) / (row[1] + 1) if row else base

    def order_for(self, ctx) -> list:
        """Intention: the walk order after these kinds - begun from the wider setting's order when there is one."""
        order = self.order.get(ctx)
        if order is None:
            wide = ctx[1:]
            parent = self.order.get(wide)
            if parent is None:
                parent = self.order[wide] = sorted(range(len(self.ways)), key=lambda w: (-self.trust(ctx, w), w))
            order = self.order[ctx] = list(parent)
        return order

    def learn(self, ctx, walked: list) -> None:
        """Intention: each walked way's count moved by whether it was right, and the order kept most trusted first."""
        order = self.order[ctx]
        for w, right in walked:
            g = self.glob[w]
            g[0] += right
            g[1] += 1
            row = self.cnt.get((ctx, w))
            if row:
                row[0] += right
                row[1] += 1
            else:
                self.cnt[(ctx, w)] = [right, 1]
        if len(walked) > RESORT:
            order.sort(key=lambda w: (-self.trust(ctx, w), w))
            return
        for w, right in walked:
            i, tr = order.index(w), self.trust(ctx, w)
            while right and i > 0 and self.trust(ctx, order[i - 1]) < tr:
                order[i - 1], order[i] = order[i], order[i - 1]
                i -= 1
            while not right and i < len(order) - 1 and self.trust(ctx, order[i + 1]) > tr:
                order[i + 1], order[i] = order[i], order[i + 1]
                i += 1
