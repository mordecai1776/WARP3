# WARP3/warp2/pieces_book/compiled/coding.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/compiled/coding.py
#  Used by   : warp2/pieces_book/compiled/{walking,named_ways}.py, door.py.
#  Uses      : warp2/pieces_book/compiled/table.py; numba (njit); numpy.
#  Description:
#    THE EXACT CODER, THE PLAIN BITS AND THE GUESSER, COMPILED. The same steps
#    as coder.py (Writer, Reader, Bits) and guess.py (Guess): a yes/no answer
#    written at the cost of how sure the guess was, in a 32-bit range with
#    shares in 4096ths; plain bits lowest first; a guess read from the widest
#    setting to the narrowest (its counts in a table, table.py). The coder's whole state is a few numbers in
#    one array (CODER), so a run of fields can stop and go on. Every number
#    is worked out in the same order with the same machine numbers as the
#    Python walk, so the bytes are the same.
#  User intention (Andrew, 2026-11-20 "do it all" - the pieces book compiled,
#    bit for bit).
# ============================================================================
"""Answers written at the cost of the guess, plain bits, and the guesser - as machine code."""
from __future__ import annotations

import numpy as np
from numba import njit

from warp2.pieces_book.compiled.table import VALUES, taken

# Intention: coder.py's widths - a 32-bit range, shares in 4096ths, a byte let go when the top bytes agree.
FULL, SHARES, SHIFT, TOP_BYTE, BYTE, LOW_BYTE = 0xFFFFFFFF, 4096, 12, 0xFF000000, 8, 0xFF
# Intention: where each of the coder's numbers is kept in its state array.
LOW, HIGH, HELD, AT, TAIL_AT = 0, 1, 2, 3, 4
CODER = 5
# Intention: guess.py's EVEN - with nothing seen a yes and a no are as likely.
EVEN = 0.5


def new_coder(coded) -> np.ndarray:
    """Intention: a coder's state - the whole range open; on the reading side the first four bytes held."""
    state = np.zeros(CODER, dtype=np.int64)
    state[HIGH] = FULL
    if coded is not None:
        state[HELD] = int.from_bytes(bytes(coded[:4]).ljust(4, b"\0"), "big")
        state[AT] = 4
    return state


@njit(cache=True)
def share(p: float) -> int:
    """Intention: a guess as a whole share, never nought and never all (coder._share)."""
    q = int(p * SHARES)
    return min(SHARES - 1, max(1, q))


@njit(cache=True)
def put(state, out, bit: int, p: float) -> None:
    """Intention: one answer written (coder.Writer.put); its finished bytes go on `out`."""
    q = share(p)
    mid = state[LOW] + ((state[HIGH] - state[LOW]) >> SHIFT) * q
    if bit:
        state[HIGH] = mid
    else:
        state[LOW] = mid + 1
    while ((state[LOW] ^ state[HIGH]) & TOP_BYTE) == 0:
        out.append(state[HIGH] >> (3 * BYTE))
        state[LOW] = (state[LOW] << BYTE) & FULL
        state[HIGH] = ((state[HIGH] << BYTE) & FULL) | LOW_BYTE


@njit(cache=True)
def get(state, coded, p: float) -> int:
    """Intention: one answer read (coder.Reader.get); p must be the guess the writer had."""
    mid = state[LOW] + ((state[HIGH] - state[LOW]) >> SHIFT) * share(p)
    if state[HELD] <= mid:
        bit = 1
        state[HIGH] = mid
    else:
        bit = 0
        state[LOW] = mid + 1
    while ((state[LOW] ^ state[HIGH]) & TOP_BYTE) == 0:
        state[LOW] = (state[LOW] << BYTE) & FULL
        state[HIGH] = ((state[HIGH] << BYTE) & FULL) | LOW_BYTE
        at = state[AT]
        nxt = np.int64(coded[at]) if at < coded.size else 0
        state[HELD] = ((state[HELD] << BYTE) & FULL) | nxt
        state[AT] = at + 1
    return bit


@njit(cache=True)
def answer(writing: bool, state, out, coded, bit: int, p: float) -> int:
    """Intention: one answer written (its bit given) or read (coder.Out.bit)."""
    if writing:
        put(state, out, bit, p)
        return bit
    return get(state, coded, p)


@njit(cache=True)
def plain(writing: bool, state, tails, bits, v: int, count: int) -> int:
    """Intention: `count` plain bits of v written lowest first, or read (coder.Out.tail); nothing when count is nought."""
    if count <= 0:
        return 0
    if writing:
        for j in range(count):
            tails.append((v >> j) & 1)
        return v
    got = 0
    at = state[TAIL_AT]
    for j in range(count):
        got |= np.int64(bits[at + j]) << j
    state[TAIL_AT] = at + count
    return got


@njit(cache=True)
def leaned(guess, i: int, p: float) -> float:
    """Intention: the guess moved by what the setting at place i has seen (guess.Guess.p, for one key). A setting
    taken but not yet seen moves nothing, as a setting not kept."""
    seen = guess[VALUES][i, 1]
    if seen:
        return (guess[VALUES][i, 0] + p) / (seen + 1)
    return p


@njit(cache=True)
def count(guess, i: int, bit: int) -> None:
    """Intention: the answer counted in the setting at place i - one more yes when it was yes, one more seen."""
    guess[VALUES][i, 0] += bit
    guess[VALUES][i, 1] += 1


@njit(cache=True)
def ask2(writing: bool, state, out, coded, guess, k1: int, k2: int, bit: int) -> int:
    """Intention: one answer at the guess of two settings, widest first, then counted in both (Guess.p, .learn)."""
    i1 = taken(guess, k1, 0)
    i2 = taken(guess, k2, 0)
    got = answer(writing, state, out, coded, bit, leaned(guess, i2, leaned(guess, i1, EVEN)))
    count(guess, i1, got)
    count(guess, i2, got)
    return got


@njit(cache=True)
def ask3(writing: bool, state, out, coded, guess, k1: int, k2: int, k3: int, bit: int) -> int:
    """Intention: one answer at the guess of three settings, widest first, then counted in all three."""
    i1 = taken(guess, k1, 0)
    i2 = taken(guess, k2, 0)
    i3 = taken(guess, k3, 0)
    got = answer(writing, state, out, coded, bit, leaned(guess, i3, leaned(guess, i2, leaned(guess, i1, EVEN))))
    count(guess, i1, got)
    count(guess, i2, got)
    count(guess, i3, got)
    return got


@njit(cache=True)
def listed(values) -> np.ndarray:
    """Intention: a typed list of whole numbers as an array, for door.py to turn into bytes."""
    got = np.empty(len(values), dtype=np.int64)
    for i in range(len(values)):
        got[i] = values[i]
    return got
