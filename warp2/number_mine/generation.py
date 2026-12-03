# WARP3/warp2/number_mine/generation.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/generation.py
#  Used by   : warp2/number_mine/mine.py; tests.
#  Uses      : numpy; stdlib math.
#  Description:
#    ONE RUN, with no wrap round. Three ways of running a seed starter (three boxes) under one
#    combination of settings. The short run keeps the rows themselves while the boxes are still
#    small, to find the rows that could come up as a seed later. The whole-number run writes out
#    every box of every row, the numbers the starters make, for as many rows as the room given
#    holds. The full run carries on until reading the whole block gives as many digits as the
#    biggest file in the warp, and keeps the size of every box of every row and a 16-byte mark of
#    every row's whole number. The seed is row 0. A run that stands still, comes back to a box
#    set it has already made, or goes to all zeros has crashed, and says on which row.
#  User intention (Andrew, 2026-11-17 16:51):
#    "It should do so by looking at the starter it is on to a set blowout point of digits needed
#    to produce the next run."
# ============================================================================
"""One seed starter grown row by row to the blowout point, boxes left to grow."""
from __future__ import annotations

import hashlib
import math

import numpy as np

_SMALL = 10 ** 15
_LOW = 2 ** 64 - 1


def length(box: int) -> int:
    """Intention: how many digits a box has (its sign is not a digit); huge boxes are sized without writing them out."""
    box = abs(box)
    if box < _SMALL:
        return len(str(box))
    size = math.log10(box)
    return len(str(box)) if abs(size - round(size)) < 1e-9 else int(size) + 1


def _mark(a: int, b: int, c: int) -> tuple:
    """Intention: a row's mark for spotting a row that comes back: each box's sign, size, top 64 bits and bottom 64 bits.
    Two different huge rows sharing all of these is not a real chance; the whole boxes are too big to hold for every row."""
    return tuple((box < 0, abs(box).bit_length(), abs(box) >> max(0, abs(box).bit_length() - 64), abs(box) & _LOW) for box in (a, b, c))


def run(seed: tuple, rule, hold, blowout: int) -> tuple:
    """Intention: (the rows made, seed first; the row it crashed on or 0). It ends before a box passes the blowout point."""
    rows, seen = [tuple(seed)], {tuple(seed)}
    a, b, c = seed
    while True:
        r = len(rows)
        a, b, c = (hold(v) for v in rule(a, b, c, r))
        if (a, b, c) == (0, 0, 0) or (a, b, c) in seen:
            return rows, r
        if max(length(a), length(b), length(c)) > blowout:
            return rows, 0
        rows.append((a, b, c))
        seen.add((a, b, c))


def whole_rows(seed: tuple, rule, hold, keep_bytes: int) -> tuple:
    """Intention: the whole numbers a seed makes, seed first, for as many rows as fit in `keep_bytes`: (every box written out one
    after another, signs and all; how many bytes each box takes). Row r is boxes 3r, 3r+1 and 3r+2. It ends at a crash."""
    a, b, c = seed
    boxes, sizes, seen, held = [], [], {_mark(a, b, c)}, 0
    while True:
        for box in (a, b, c):
            raw = box.to_bytes(box.bit_length() // 8 + 1, "little", signed=True)
            boxes.append(raw)
            sizes.append(len(raw))
            held += len(raw)
        r = len(sizes) // 3
        a, b, c = (hold(v) for v in rule(a, b, c, r))
        mark = _mark(a, b, c)
        if held >= keep_bytes or (a, b, c) == (0, 0, 0) or mark in seen:
            return b"".join(boxes), sizes
        seen.add(mark)


def number_mark(row: tuple) -> bytes:
    """Intention: a 16-byte mark of the number a row is (its three boxes, signs and all). The same number always gives the same
    mark, so a number can be looked up to the starter that makes it without the whole number being kept."""
    marker = hashlib.blake2b(digest_size=16)
    for box in row:
        raw = box.to_bytes(box.bit_length() // 8 + 1, "little", signed=True)
        marker.update(len(raw).to_bytes(8, "little"))
        marker.update(raw)
    return marker.digest()


def profile(seed: tuple, rule, hold, block_digits: int) -> tuple:
    """Intention: the full run: (digits of every box of every row, seed first; the 16-byte mark of the number every row is;
    the row it crashed on or 0). It runs until the whole block read off is `block_digits` long. The rows themselves are not
    held (one run is as big as the biggest file); any row is made again from its seed and row number."""
    a, b, c = seed
    sizes, marks, seen, total = [(length(a), length(b), length(c))], [number_mark((a, b, c))], {_mark(a, b, c)}, 0
    while total < block_digits:
        r = len(sizes)
        a, b, c = (hold(v) for v in rule(a, b, c, r))
        mark = _mark(a, b, c)
        if (a, b, c) == (0, 0, 0) or mark in seen:
            return np.array(sizes, dtype=np.int64), np.frombuffer(b"".join(marks), dtype=np.uint8).reshape(-1, 16), r
        seen.add(mark)
        sizes.append((length(a), length(b), length(c)))
        marks.append(number_mark((a, b, c)))
        total += sum(sizes[-1])
    return np.array(sizes, dtype=np.int64), np.frombuffer(b"".join(marks), dtype=np.uint8).reshape(-1, 16), 0
