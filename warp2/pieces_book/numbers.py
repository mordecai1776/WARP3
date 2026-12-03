# WARP3/warp2/pieces_book/numbers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/numbers.py
#  Used by   : warp2/pieces_book/named.py.
#  Uses      : warp2/pieces_book/{coder,state}.py (their objects).
#  Description:
#    A WHOLE NUMBER KEPT IN THREE PARTS. Its size in bits, written as yes/no
#    steps down a tree and guessed from the last size of the same kind; its
#    lowest bit, guessed (a time kept as a doubled step plus one is always odd
#    - the guesser learns that in a few fields); the bits between, plain.
#    Written and read through the one door (coder.Out).
#  User intention (Andrew, 2026-11-18 03:19): the tag system and compression by function
#    "are both easy forms for the eye to learn on and it learns higher and
#    higher forms each time". (03:21): "all we need is one among thousands to
#    be right". BUILD_LOG 1640p.
# ============================================================================
"""A whole number as its size (guessed), its lowest bit (guessed) and the bits between (plain)."""
from __future__ import annotations

# Intention: sizes run 0..63 bits, so six yes/no steps name one.
STEPS = 6


def size_code(io, st, kind: int, size) -> int:
    """Intention: a size in bits written (or read when None) down the tree, guessed from the kind's last size."""
    node, last, g = 1, st.last_size[kind], st.guess
    for b in range(STEPS - 1, -1, -1):
        keys = (("z", kind, node), ("z", kind, node, last))
        bit = io.bit(None if size is None else (size >> b) & 1, g.p(keys))
        g.learn(keys, bit)
        node = node * 2 + bit
    st.last_size[kind] = node - (1 << STEPS)
    return node - (1 << STEPS)


def number(io, st, kind: int, v) -> int:
    """Intention: a whole number written (or read when None): size, lowest bit, then the bits between."""
    size = size_code(io, st, kind, None if v is None else v.bit_length())
    if size < 2:
        return size
    tail = None if v is None else v - (1 << (size - 1))
    keys = (("lo", kind), ("lo", kind, st.o1))
    lo = io.bit(None if v is None else tail & 1, st.guess.p(keys))
    st.guess.learn(keys, lo)
    rest = io.tail(None if v is None else tail >> 1, size - 2)
    return (1 << (size - 1)) | (rest << 1) | lo
