# WARP3/warp2/pieces_book/compiled/offer_read.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/compiled/offer_read.py
#  Used by   : warp2/pieces_book/compiled/walking.py.
#  Uses      : warp2/pieces_book/compiled/table.py, pieces_book/offers.py (NONE, LIMIT); numba (njit); numpy.
#  Description:
#    A WAY'S OFFER ON THE READING SIDE, COMPILED. The same steps as
#    reader.py and hashing.py (one_hash, one_key): every field read is given
#    its number; each setting (mask) keeps the last two places its number was
#    seen; a way's offer for the next field is worked out from the fields
#    already read. Way kinds are numbers here (KINDS, in the order of
#    offers.FAMILY); a way is (kind, how far back or which mask, a, b).
#  User intention (Andrew, 2026-11-20 "do it all" - the pieces book compiled,
#    bit for bit).
# ============================================================================
"""Each way's offer for the next field, worked out from the fields read so far - reader.py as machine code."""
from __future__ import annotations

import numpy as np
from numba import njit

from warp2.pieces_book.compiled.table import FILLED, VALUES, place, taken
from warp2.pieces_book.offers import LIMIT, NONE

# Intention: hashing.py's mixing numbers and turns, as 64-bit machine numbers (they wrap as hashing.WRAP does).
ADD, MUL1, MUL2, STEP = (np.uint64(0x632BE59BD9B4E019), np.uint64(0x9E3779B97F4A7C15),
                         np.uint64(0xBF58476D1CE4E5B9), np.uint64(0x100000001B3))
S1, S2, S3 = np.uint64(29), np.uint64(32), np.uint64(31)
# Intention: a way's kind as a number, by its name in offers.FAMILY.
KINDS = {"a1": 0, "a2": 1, "dl": 2, "st": 3, "df": 4, "sm": 5, "bk": 6, "ln": 7}
A1, A2, DL, ST, DF, SM, BK, LN = 0, 1, 2, 3, 4, 5, 6, 7


@njit(cache=True)
def one_hash(v: int):
    """Intention: one field's number (hashing.one_hash)."""
    x = (np.uint64(v) + ADD) * MUL1
    x ^= x >> S1
    x = x * MUL2
    return x ^ (x >> S2)


@njit(cache=True)
def one_key(hashes, t: int, offsets, start: int, size: int):
    """Intention: the setting's number at place t (hashing.one_key); the mask is offsets[start:start + size]."""
    k = np.uint64(0)
    for j in range(size):
        k = k * STEP + hashes[t - offsets[start + j]]
    return k ^ (k >> S3)


@njit(cache=True)
def look(hashes, t: int, offsets, starts, sizes, tops, seen, keys, valid, t1s, t2s) -> None:
    """Intention: for every mask, the last two places its setting at place t was seen (Setting.look). `seen` holds
    (setting's number, mask) -> last place, the place before."""
    for m in range(starts.size):
        if t < tops[m]:
            valid[m] = 0
            t1s[m] = -1
            t2s[m] = -1
            continue
        key = np.int64(one_key(hashes, t, offsets, starts[m], sizes[m]))
        keys[m] = key
        valid[m] = 1
        i = place(seen, key, m)
        if seen[FILLED][i]:
            t1s[m] = seen[VALUES][i, 0]
            t2s[m] = seen[VALUES][i, 1]
        else:
            t1s[m] = -1
            t2s[m] = -1


@njit(cache=True)
def push(t: int, seen, keys, valid, t1s) -> None:
    """Intention: place t's setting is now the last one seen, for every mask (Setting.push)."""
    for m in range(valid.size):
        if valid[m]:
            i = taken(seen, keys[m], m)
            seen[VALUES][i, 0] = t
            seen[VALUES][i, 1] = t1s[m]


@njit(cache=True)
def one(out, i: int) -> int:
    """Intention: the field at place i when it is a usable number, else NONE (reader._one)."""
    if i < 0:
        return NONE
    v = out[i]
    return v if 0 <= v < LIMIT else NONE


@njit(cache=True)
def offer(w: int, kinds, backs, firsts, seconds, out, t: int, t1s, t2s) -> int:
    """Intention: what way w offers for the field at place t (reader.one_offer)."""
    kind = kinds[w]
    if kind == BK:
        return one(out, t - backs[w])
    if kind == LN:
        b1, b2 = one(out, t - backs[w]), one(out, t - 2 * backs[w])
        if b1 < 0 or b2 < 0 or b1 == b2:
            return NONE
        return 2 * b1 - b2 if 2 * b1 - b2 >= 0 else NONE
    m = backs[w]
    t1 = t1s[m]
    if t1 < 0:
        return NONE
    v1 = one(out, t1)
    if kind == A1:
        return v1
    if kind == A2:
        return one(out, t2s[m])
    if kind == DL:
        v2 = one(out, t2s[m])
        if v1 < 0 or v2 < 0 or v1 == v2 or 2 * v1 - v2 < 0:
            return NONE
        return 2 * v1 - v2
    a = firsts[w]
    xa, ya = one(out, t - a), one(out, t1 - a)
    if v1 < 0 or xa < 0 or ya < 0:
        return NONE
    if kind == ST:
        v = xa + v1 - ya
        return v if v >= 0 else NONE
    b = seconds[w]
    xb, yb = one(out, t - b), one(out, t1 - b)
    if xb < 0 or yb < 0:
        return NONE
    v = xa - xb + v1 - ya + yb if kind == DF else xa + xb + v1 - ya - yb
    return v if v >= 0 else NONE
