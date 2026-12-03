# WARP3/warp2/pieces_book/walk.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/walk.py
#  Used by   : warp2/pieces_book/kept.py.
#  Uses      : warp2/pieces_book/{named,offers}.py; the State and Out it is handed.
#  Description:
#    ONE FIELD THROUGH THE WALK. The ways are taken in the order the book
#    trusts them after the last two kinds of field; each one's offer that has
#    not been turned down already is asked 'is this it?' - a yes or no at the
#    cost of the guess - and the walk stops at the first yes. What is kept is
#    where it stopped. A way never has to be named: a reader walks the same
#    order with the same offers. When no way has the field it goes to the named
#    ways (named.py). The counts move after every field, so the order is always
#    the freshest one both sides can know.
#  User intention (Andrew, 2026-11-18 03:19): the tag system and compression by function
#    "are both easy forms for the eye to learn on and it learns higher and
#    higher forms each time". (03:21): "all we need is one among thousands to
#    be right". BUILD_LOG 1640p.
# ============================================================================
"""One field: the ways walked best first until one has it; the named ways when none does."""
from __future__ import annotations

from warp2.pieces_book.named import named_field
from warp2.pieces_book.offers import NONE

# Intention: how many answers down the walk still count as their own setting for the guesser; later ones share one.
DEEP = 6
# Intention: trust is read in this many steps as a setting (a way right 7 times in 8 is guessed apart from one right half).
STEPS = 8


def field(st, offer, io, v, far, back) -> tuple:
    """Intention: one field written (v given) or read (v None) - (the field, the kind it was kept by, ways tried)."""
    o1, o2 = st.o1, st.o2
    ctx = (o2, o1)
    g = st.guess
    turned_down: set = set()
    walked, first, found, asked = [], NONE, None, 0
    io.what = "walk"
    for w in list(st.order_for(ctx)):
        val = offer(w)
        if val < 0:
            continue
        if val in turned_down:
            walked.append((w, 0))
            continue
        if first == NONE:
            first = val
        depth = min(asked, DEEP)
        sure = int(st.trust(ctx, w) * STEPS)
        keys = (("r", depth), ("r", depth, sure), ("r", depth, sure, o1))
        bit = io.bit(None if v is None else int(val == v), g.p(keys))
        g.learn(keys, bit)
        asked += 1
        walked.append((w, bit))
        if bit:
            found = (w, val)
            break
        turned_down.add(val)
    st.learn(ctx, walked)
    if found:
        kind, v = found
    else:
        v, kind = named_field(io, st, v, first, far, back)
    st.o2, st.o1 = o1, kind
    return v, kind, len(walked)
