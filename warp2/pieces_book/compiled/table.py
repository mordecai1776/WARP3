# WARP3/warp2/pieces_book/compiled/table.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/compiled/table.py
#  Used by   : warp2/pieces_book/compiled/{coding,learned,offer_read,walking}.py, door.py.
#  Uses      : numba (njit); numpy.
#  Description:
#    COUNTS KEPT BY A PAIR OF WHOLE NUMBERS, IN ARRAYS. The walk keeps many
#    counts by setting - the guesser's yes and seen, the book's right and
#    tried, where each setting was last seen. numba's typed dicts were most
#    of the compiled walk's time (measured 2026-11-22: about 9 microseconds a
#    field read); this keeps them in plain arrays instead: a place is found
#    from the pair's mixed bits and the next places after it. A table is
#    (pairs, filled, values, used). It is never more than half full: a run
#    stops before a field that could fill it past that (`roomy`) and door.py
#    gives it twice the room (`grown`). Only where counts are kept changes -
#    every count is the same as the Python walk's.
#  User intention (Andrew, 2026-11-20 "do it all" - the pieces book compiled,
#    bit for bit; 2026-11-22 "Keep going").
# ============================================================================
"""Counts kept by pairs of whole numbers in flat arrays, found by their mixed bits - quicker than typed dicts."""
from __future__ import annotations

import numpy as np
from numba import njit

# Intention: the mixing numbers (splitmix64's) - only where a pair is put; any mix gives the same counts. Every bit of
# both numbers must reach the low bits the place is read from: the settings differ mostly in their high bits.
MIX1, MIX2, MIX3 = np.uint64(0x9E3779B97F4A7C15), np.uint64(0xBF58476D1CE4E5B9), np.uint64(0x94D049BB133111EB)
T1, T2, T3 = np.uint64(30), np.uint64(27), np.uint64(31)
# Intention: where a table's numbers are in its tuple.
PAIRS, FILLED, VALUES, USED = 0, 1, 2, 3


def new_table(room: int, columns: int) -> tuple:
    """Intention: an empty table with room for `room` pairs (a power of two) and `columns` counts each."""
    room = 1 << max(int(room) - 1, 1).bit_length()
    return (np.zeros((room, 2), np.int64), np.zeros(room, np.uint8), np.zeros((room, columns), np.int64),
            np.zeros(1, np.int64))


@njit(cache=True)
def place(table, a: int, b: int) -> int:
    """Intention: the place the pair (a, b) has, or the empty place it would take."""
    pairs, filled = table[PAIRS], table[FILLED]
    last = filled.size - 1
    x = np.uint64(a) + np.uint64(b) * MIX1
    x ^= x >> T1
    x *= MIX2
    x ^= x >> T2
    x *= MIX3
    x ^= x >> T3
    i = np.int64(x & np.uint64(last))
    while filled[i] and not (pairs[i, 0] == a and pairs[i, 1] == b):
        i = (i + 1) & last
    return i


@njit(cache=True)
def value(table, a: int, b: int, column: int, empty: int) -> int:
    """Intention: the count kept for (a, b) in `column`, or `empty` when the pair has none."""
    i = place(table, a, b)
    return table[VALUES][i, column] if table[FILLED][i] else empty


@njit(cache=True)
def has(table, a: int, b: int) -> bool:
    """Intention: whether the pair (a, b) is kept."""
    return table[FILLED][place(table, a, b)] == 1


@njit(cache=True)
def taken(table, a: int, b: int) -> int:
    """Intention: the pair's place, taken (counts nought) when it was empty."""
    i = place(table, a, b)
    if not table[FILLED][i]:
        table[FILLED][i] = 1
        table[PAIRS][i, 0] = a
        table[PAIRS][i, 1] = b
        table[VALUES][i, :] = 0
        table[USED][0] += 1
    return i


@njit(cache=True)
def add(table, a: int, b: int, column: int, amount: int) -> None:
    """Intention: `amount` added to the pair's count in `column`."""
    i = taken(table, a, b)
    table[VALUES][i, column] += amount


@njit(cache=True)
def put(table, a: int, b: int, column: int, v: int) -> None:
    """Intention: the pair's count in `column` set to v."""
    i = taken(table, a, b)
    table[VALUES][i, column] = v


@njit(cache=True)
def roomy(table, more: int) -> bool:
    """Intention: whether `more` new pairs still leave the table at most half full."""
    return 2 * (table[USED][0] + more) <= table[FILLED].size


@njit(cache=True)
def moved_into(old, new) -> None:
    """Intention: every pair of `old` put in `new` with its counts."""
    for i in range(old[FILLED].size):
        if old[FILLED][i]:
            j = taken(new, old[PAIRS][i, 0], old[PAIRS][i, 1])
            new[VALUES][j, :] = old[VALUES][i, :]


def grown(table: tuple, more: int) -> tuple:
    """Intention: the same table with room for twice what it holds and `more` besides."""
    bigger = new_table(4 * (int(table[USED][0]) + more), table[VALUES].shape[1])
    moved_into(table, bigger)
    return bigger
