# WARP3/warp2/pieces_book/compiled/named_ways.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/compiled/named_ways.py
#  Used by   : warp2/pieces_book/compiled/walking.py.
#  Uses      : warp2/pieces_book/compiled/{keys,coding}.py; numba (njit); numpy.
#  Description:
#    A FIELD KEPT BY A NAMED WAY, COMPILED. The same steps as numbers.py
#    (a whole number: its size down a tree of six answers, guessed from the
#    way's last size; its lowest bit; the bits between, plain) and
#    named.py's named_field (which named way, asked in the book's order; then
#    its parts). Near, far back, round, power and "as it is" are made here.
#    A number made by the number mine or from the vault is made in Python:
#    its parts are read here and handed back (door.py makes the field).
#    `sizes_last` is each named way's last size, by -kind.
#  User intention (Andrew, 2026-11-20 "do it all" - the pieces book compiled,
#    bit for bit).
# ============================================================================
"""A field by a named way - which one, then its parts - numbers.py and named.py as machine code."""
from __future__ import annotations

import numpy as np
from numba import njit

from warp2.pieces_book.compiled import keys
from warp2.pieces_book.compiled.coding import answer, ask2, plain

# Intention: named.py's named ways.
NEAR, FAR, ROUND, POWER, LIT = -1, -2, -3, -4, -5
TEN = 10
# Intention: numbers.py's STEPS - sizes run 0..63 bits, six answers name one.
STEPS = 6


@njit(cache=True)
def bit_length(v: int) -> int:
    """Intention: how many bits a number at or above nought takes (int.bit_length)."""
    n = 0
    while v:
        v >>= 1
        n += 1
    return n


@njit(cache=True)
def size_code(writing, state, out, coded, guess, sizes_last, kind: int, size: int) -> int:
    """Intention: a size written (or read) down the tree, guessed from the way's last size (numbers.size_code)."""
    node, last = 1, sizes_last[-kind]
    for b in range(STEPS - 1, -1, -1):
        bit = ask2(writing, state, out, coded, guess, keys.z1(kind, node), keys.z2(kind, node, last),
                   (size >> b) & 1 if writing else 0)
        node = node * 2 + bit
    sizes_last[-kind] = node - (1 << STEPS)
    return node - (1 << STEPS)


@njit(cache=True)
def number(writing, state, out, coded, tails, bits, guess, sizes_last, kind: int, o1: int, v: int) -> int:
    """Intention: a whole number written (or read): size, lowest bit, then the bits between (numbers.number)."""
    size = size_code(writing, state, out, coded, guess, sizes_last, kind, bit_length(v) if writing else 0)
    if size < 2:
        return size
    tail = v - (1 << (size - 1)) if writing else 0
    lo = ask2(writing, state, out, coded, guess, keys.lo1(kind), keys.lo2(kind, o1), tail & 1)
    rest = plain(writing, state, tails, bits, tail >> 1, size - 2)
    return (1 << (size - 1)) | (rest << 1) | lo


@njit(cache=True)
def which(writing, state, out, coded, guess, asked, o1: int, kind: int) -> int:
    """Intention: which named way keeps the field - the book's ways asked in order, "as it is" when none says yes."""
    for j in range(asked.size):
        way = asked[j]
        if ask2(writing, state, out, coded, guess, keys.f1(way), keys.f2(way, o1), 1 if way == kind else 0):
            return way
    return LIT


@njit(cache=True)
def power_of(base: int, times: int) -> int:
    """Intention: base multiplied by itself `times` times, as Python's ** gives for whole numbers."""
    got = 1
    for _ in range(times):
        got *= base
    return got


@njit(cache=True)
def named_field(writing, state, out, coded, tails, bits, guess, sizes_last, asked, made_parts, o1: int,
                first: int, kind: int, parts, v: int, done, at: int, made) -> tuple:
    """Intention: one field by a named way (named.named_field) - (the field, the way). Writing: `kind` and `parts`
    are what named.choices gave. Reading: a way made by the mine or the vault has its parts put in `made` and the
    field is left to Python (the field given back is then NONE-like: 0, and the way says which)."""
    got = which(writing, state, out, coded, guess, asked, o1, kind)
    if got == NEAR:
        neg = ask2(writing, state, out, coded, guess, keys.s1(), keys.s2(o1), 1 if writing and parts[0] < 0 else 0)
        d = number(writing, state, out, coded, tails, bits, guess, sizes_last, got, o1,
                   abs(parts[0]) if writing else 0)
        return (first - d if neg else first + d), got
    if got == FAR:
        dist = number(writing, state, out, coded, tails, bits, guess, sizes_last, got, o1, parts[0] if writing else 0)
        return (v if writing else done[at - dist]), got
    if got == ROUND:
        m = number(writing, state, out, coded, tails, bits, guess, sizes_last, got, o1, parts[0] if writing else 0)
        z = number(writing, state, out, coded, tails, bits, guess, sizes_last, got, o1, parts[1] if writing else 0)
        return m * power_of(TEN, z), got
    if got == POWER:
        b = number(writing, state, out, coded, tails, bits, guess, sizes_last, got, o1, parts[0] if writing else 0)
        e = number(writing, state, out, coded, tails, bits, guess, sizes_last, got, o1, parts[1] if writing else 0)
        return power_of(b, e), got
    many = made_parts[-got]
    if many:
        for k in range(many):
            made[k] = number(writing, state, out, coded, tails, bits, guess, sizes_last, got, o1,
                             parts[k] if writing else 0)
        return (v if writing else 0), got
    return number(writing, state, out, coded, tails, bits, guess, sizes_last, got, o1, v if writing else 0), got
