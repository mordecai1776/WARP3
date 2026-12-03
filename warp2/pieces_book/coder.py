# WARP3/warp2/pieces_book/coder.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/coder.py
#  Used by   : warp2/pieces_book/{numbers,walk,kept}.py; tests/.
#  Uses      : numpy; (stdlib) math, collections.
#  Description:
#    THE EXACT CODER. A yes or no is written at the cost of how sure the guess
#    was (a 32-bit range coder with 12-bit shares, the carry-free form lpaq
#    uses); plain bits (the bits of a number between its top and lowest bit,
#    where there is nothing to guess) are packed end to end. `Out` is one door
#    for a writer and a reader: bit(b, p) writes b, or reads when b is None;
#    the same for tail(v, count). What each kind of thing cost is counted as it
#    is written.
#  User intention (Andrew, 2026-11-18 03:19): the tag system and compression by function
#    "are both easy forms for the eye to learn on and it learns higher and
#    higher forms each time". (03:21): "all we need is one among thousands to
#    be right". BUILD_LOG 1640p.
# ============================================================================
"""Yes/no answers at the cost of the guess, plain bits packed; one door for writing and reading."""
from __future__ import annotations

import math
from collections import Counter

import numpy as np

# Intention: the coder's own widths - a 32-bit range, shares in 4096ths, a byte let go when the top bytes agree.
FULL, SHARES, SHIFT, TOP_BYTE, BYTE = 0xFFFFFFFF, 4096, 12, 0xFF000000, 8


def _share(p: float) -> int:
    """Intention: a guess as a whole share, never nought and never all."""
    return min(SHARES - 1, max(1, int(p * SHARES)))


class Writer:
    """Intention: yes/no answers written at the cost of how sure the guess was."""

    def __init__(self) -> None:
        """Intention: the whole range open, nothing written, no bits spent."""
        self.x1, self.x2, self.out, self.bits = 0, FULL, bytearray(), 0.0

    def put(self, bit: int, p: float) -> None:
        """Intention: one answer written; p is how sure the guess was of a yes."""
        q = _share(p)
        self.bits -= math.log2(q / SHARES if bit else 1 - q / SHARES)
        mid = self.x1 + ((self.x2 - self.x1) >> SHIFT) * q
        if bit:
            self.x2 = mid
        else:
            self.x1 = mid + 1
        while (self.x1 ^ self.x2) & TOP_BYTE == 0:
            self.out.append(self.x2 >> (3 * BYTE))
            self.x1 = (self.x1 << BYTE) & FULL
            self.x2 = ((self.x2 << BYTE) & FULL) | (2 ** BYTE - 1)

    def done(self) -> bytes:
        """Intention: everything written, closed so a reader can read the last answers."""
        return bytes(self.out) + self.x1.to_bytes(4, "big")


class Reader:
    """Intention: the same answers read back, given the same guesses."""

    def __init__(self, raw: bytes) -> None:
        """Intention: the range open on the first four bytes."""
        self.x1, self.x2, self.raw, self.at = 0, FULL, raw, 4
        self.x = int.from_bytes(raw[:4].ljust(4, b"\0"), "big")

    def get(self, p: float) -> int:
        """Intention: one answer read; p must be the guess the writer had."""
        mid = self.x1 + ((self.x2 - self.x1) >> SHIFT) * _share(p)
        if self.x <= mid:
            bit, self.x2 = 1, mid
        else:
            bit, self.x1 = 0, mid + 1
        while (self.x1 ^ self.x2) & TOP_BYTE == 0:
            self.x1 = (self.x1 << BYTE) & FULL
            self.x2 = ((self.x2 << BYTE) & FULL) | (2 ** BYTE - 1)
            self.x = ((self.x << BYTE) & FULL) | (self.raw[self.at] if self.at < len(self.raw) else 0)
            self.at += 1
        return bit


class Bits:
    """Intention: plain bits written and read end to end, lowest bit of each number first."""

    def __init__(self, raw: bytes | None = None) -> None:
        """Intention: a writer when given nothing, a reader over the bytes when given them."""
        self.w = [] if raw is None else None
        self.r = None if raw is None else np.unpackbits(np.frombuffer(raw, dtype=np.uint8)).tolist()
        self.at = 0

    def put(self, v: int, count: int) -> None:
        """Intention: `count` bits of v, kept until done()."""
        self.w.append((v, count))

    def get(self, count: int) -> int:
        """Intention: the next `count` bits as a number."""
        v, r, at = 0, self.r, self.at
        for j in range(count):
            v |= r[at + j] << j
        self.at = at + count
        return v

    def done(self) -> bytes:
        """Intention: every bit put, packed into bytes."""
        bits = np.zeros(sum(c for _, c in self.w), dtype=np.uint8)
        at = 0
        for v, c in self.w:
            for j in range(c):
                bits[at + j] = (v >> j) & 1
            at += c
        return np.packbits(bits).tobytes()


class Out:
    """Intention: one door for a writer and a reader, and the count of what each kind of thing cost."""

    def __init__(self, coded: bytes | None = None, tails: bytes | None = None) -> None:
        """Intention: a writer when given nothing; a reader over the two kept streams when given them."""
        self.w = Writer() if coded is None else None
        self.r = Reader(coded) if coded is not None else None
        self.b = Bits(tails)
        self.spent = Counter()
        self.what = "walk"

    def bit(self, b, p: float) -> int:
        """Intention: write b at the guess p, or read it when b is None."""
        if self.w is None:
            return self.r.get(p)
        before = self.w.bits
        self.w.put(b, p)
        self.spent[self.what] += self.w.bits - before
        return b

    def tail(self, v, count: int) -> int:
        """Intention: write `count` plain bits of v, or read them when v is None."""
        if count <= 0:
            return 0
        if self.w is None:
            return self.b.get(count)
        self.b.put(v, count)
        self.spent[self.what + ", plain bits"] += count
        return v

    def done(self) -> tuple:
        """Intention: the two kept streams of a writer."""
        return self.w.done(), self.b.done()
