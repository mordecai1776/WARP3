# WARP3/warp2/pieces_book/compiled/keys.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/compiled/keys.py
#  Used by   : warp2/pieces_book/compiled/{learned,walking,named_ways}.py.
#  Uses      : numba (njit).
#  Description:
#    THE SETTINGS AS WHOLE NUMBERS. The Python walk names a guesser's setting
#    by a tuple - ("r", depth), ("f", way, last kind), ... - and the book's
#    counts by (the last two kinds, way). Here each is one whole number, made
#    so no two settings ever share one: a tag for the family in the high bits,
#    then each part in its own room. A kind is moved up by SHIFT so the named
#    ways (-1 to -11) and "no field yet" (-9) are never below nought. Only
#    names change - every count and every guess is the same as the Python
#    walk's.
#  User intention (Andrew, 2026-11-20 "do it all" - the pieces book compiled,
#    bit for bit).
# ============================================================================
"""The guesser's and the book's settings named by whole numbers that never collide."""
from __future__ import annotations

from numba import njit

# Intention: what a kind is moved up by - the lowest kind is -11 (a named way), so every moved kind is above nought.
SHIFT = 32
# Intention: the room a moved kind has (a book never holds a million ways; door.py checks it).
KIND_ROOM = 1 << 20
# Intention: where the family tag starts.
TAG = 56


@njit(cache=True)
def moved(kind: int) -> int:
    """Intention: a kind (a way's place, a named way, or "no field yet") as a number at or above nought."""
    return kind + SHIFT


@njit(cache=True)
def r1(depth: int) -> int:
    """Intention: ("r", depth)."""
    return (1 << TAG) | depth


@njit(cache=True)
def r2(depth: int, sure: int) -> int:
    """Intention: ("r", depth, sure)."""
    return (2 << TAG) | (depth << 8) | sure


@njit(cache=True)
def r3(depth: int, sure: int, o1: int) -> int:
    """Intention: ("r", depth, sure, last kind)."""
    return (3 << TAG) | (depth << 40) | (sure << 32) | moved(o1)


@njit(cache=True)
def f1(way: int) -> int:
    """Intention: ("f", named way)."""
    return (4 << TAG) | moved(way)


@njit(cache=True)
def f2(way: int, o1: int) -> int:
    """Intention: ("f", named way, last kind)."""
    return (5 << TAG) | (moved(way) << 24) | moved(o1)


@njit(cache=True)
def s1() -> int:
    """Intention: ("s",)."""
    return 6 << TAG


@njit(cache=True)
def s2(o1: int) -> int:
    """Intention: ("s", last kind)."""
    return (7 << TAG) | moved(o1)


@njit(cache=True)
def z1(kind: int, node: int) -> int:
    """Intention: ("z", named way, node)."""
    return (8 << TAG) | (moved(kind) << 16) | node


@njit(cache=True)
def z2(kind: int, node: int, last: int) -> int:
    """Intention: ("z", named way, node, its last size)."""
    return (9 << TAG) | (moved(kind) << 40) | (node << 32) | last


@njit(cache=True)
def lo1(kind: int) -> int:
    """Intention: ("lo", named way)."""
    return (10 << TAG) | moved(kind)


@njit(cache=True)
def lo2(kind: int, o1: int) -> int:
    """Intention: ("lo", named way, last kind)."""
    return (11 << TAG) | (moved(kind) << 24) | moved(o1)


@njit(cache=True)
def setting(o2: int, o1: int) -> int:
    """Intention: the last two kinds (o2, o1) as one number at or above nought."""
    return moved(o2) * KIND_ROOM + moved(o1)


@njit(cache=True)
def wide(o1: int) -> int:
    """Intention: the wider setting - the last kind alone - as a number below nought, so it never meets a full one."""
    return -(moved(o1) + 1)
