# WARP3/projects/behemoth_eye/eye/ladder/values.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/values.py
#  Used by   : ladder/levels.py (its coarse view), ladder/glimpse.py (its
#              rungs), ladder/looks.py (how deep a value goes), eye/eye.py,
#              ladder/tests.
#  Uses      : numpy; (stdlib) math.
#  Description:
#    Every value, of any type and any size, as a ladder of rungs in -1..1.
#    Rung 0 is the value against its channel's own frame (the largest value
#    in that channel sets it), as a smooth float — the whole picture at a
#    glance. Rungs 1, 2, 3 ... are exact detail steps, each finer than the
#    last by a factor of RUNG_BASE. A value needs as many rungs as its own
#    precision asks for and no more; together its rungs give the value back
#    EXACTLY — every float, every whole number of any length.
#  User intention (Andrew, 2026-09-19):
#    "No we need much more complex solutions for that that work a higher
#    level of the data." Nothing bounds a value to a fixed number of bits;
#    how deep the Eye reads a value is set by need, and the value's own
#    precision is the only limit.
# ============================================================================
"""Values as exact ladders of -1..1 rungs, as deep as each value needs."""
from __future__ import annotations

import math

import numpy as np

# Intention: each rung is finer than the one before by 2**RUNG_BITS. It is
# how finely one rung divides the value, never how much of it can be held:
# a value simply has more rungs.
RUNG_BITS = 8
RUNG_BASE = 1 << RUNG_BITS
HALF_BASE = RUNG_BASE // 2

# Intention: the vectorised path holds mantissas below 2**MAX_FAST_BITS so a
# rung's shift can never overflow 64 bits; anything longer takes the exact
# Python-integer path.
MAX_FAST_BITS = 55


def _split_fast(data: np.ndarray) -> tuple:
    """Each value as (M, E) with value = M * 2**E exactly, in int64.

    Intention: floats through frexp (every float16/32/64 mantissa fits 53
    bits); whole numbers as themselves.
    """
    if data.dtype.kind == "f":
        wide = data.astype(np.float64)
        finite = np.isfinite(wide)
        mant, expo = np.frexp(np.where(finite, wide, 0.0))
        return _trimmed(np.ldexp(mant, 53).astype(np.int64), (expo - 53).astype(np.int64), ~finite)
    return _trimmed(data.astype(np.int64), np.zeros(data.shape, np.int64), np.zeros(data.shape, bool))


def _trimmed(mant: np.ndarray, expo: np.ndarray, special: np.ndarray) -> tuple:
    """The same values with the trailing zero bits moved from the mantissa into the exponent.

    Intention: a value's depth is then its OWN precision — 1.0 needs one
    rung, not the 53 bits its float happens to be stored in.
    """
    low = mant & -mant
    _, bits = np.frexp(np.abs(low).astype(np.float64))
    zeros = np.where(mant != 0, bits - 1, 0).astype(np.int64)
    return mant >> zeros, expo + zeros, special


def _split_exact(value) -> tuple:
    """One value as (M, E), exactly, for any Python number.

    Intention: the slow path, for whole numbers too long for 64 bits and for
    anything held as a Python object.
    """
    if isinstance(value, (bool, np.bool_)):
        return int(value), 0, False
    if isinstance(value, (int, np.integer)):
        value = int(value)
        zeros = (value & -value).bit_length() - 1 if value else 0
        return value >> zeros, zeros, False
    value = float(value)
    if not math.isfinite(value):
        return 0, 0, True
    num, den = value.as_integer_ratio()
    zeros = (num & -num).bit_length() - 1 if num else 0
    return num >> zeros, zeros - (den.bit_length() - 1), False


def _bits(mant) -> np.ndarray:
    """Intention: how many bits each mantissa's size takes (0 for zero)."""
    size = np.abs(mant.astype(np.float64))
    _, expo = np.frexp(size)
    return np.where(size > 0, expo, 0).astype(np.int64)


class ValueLadder:
    """One array's values as rungs, per channel.

    Intention: the data itself is kept untouched beside the ladder; the
    ladder is how the Eye reads it, and `rebuild` proves the rungs hold all
    of it.
    """

    def __init__(self, data) -> None:
        """Intention: split every value exactly, then set each channel's frame from its largest value."""
        self.data = np.asarray(data)
        if self.data.dtype == bool:
            self.data = self.data.astype(np.uint8)
        self.channels = int(self.data.shape[0])
        self.fast = self._fits_fast()
        if self.fast:
            self.mant, self.expo, self.special = _split_fast(self.data)
            top = np.where(self.mant != 0, self.expo + _bits(self.mant), np.iinfo(np.int64).min)
        else:
            parts = [_split_exact(v) for v in self.data.reshape(-1).tolist()]
            self.mant = np.array([p[0] for p in parts], dtype=object).reshape(self.data.shape)
            self.expo = np.array([p[1] for p in parts], dtype=np.int64).reshape(self.data.shape)
            self.special = np.array([p[2] for p in parts], dtype=bool).reshape(self.data.shape)
            top = np.array([(e + abs(m).bit_length()) if m else np.iinfo(np.int64).min
                            for m, e in zip(self.mant.reshape(-1), self.expo.reshape(-1))],
                           dtype=np.int64).reshape(self.data.shape)
        # Intention: one more bit than the largest value needs, so every
        # rung-0 value is inside (-1/2, 1/2) and the first detail rung holds
        # the value's top part.
        flat = top.reshape(self.channels, -1)
        most = flat.max(axis=1) if flat.shape[1] else np.full(self.channels, np.iinfo(np.int64).min)
        self.frame = np.where(most > np.iinfo(np.int64).min, most + 1, 0).astype(np.int64)
        frame = self.frame.reshape((-1,) + (1,) * (self.data.ndim - 1))
        gap = frame - self.expo
        self.depth = np.where(self._nonzero(), np.maximum(0, -(-gap // RUNG_BITS)), 0).astype(np.int64)

    def _fits_fast(self) -> bool:
        """Intention: whether every mantissa fits the vectorised path without overflow."""
        kind = self.data.dtype.kind
        if kind == "f":
            return True
        if kind in "iu" and self.data.dtype.itemsize <= 4:
            return True
        if kind in "iu" and self.data.size:
            big = int(np.abs(self.data.astype(np.float64)).max())
            return big < (1 << (MAX_FAST_BITS - 1))
        return kind in "iu"

    def _nonzero(self) -> np.ndarray:
        """Intention: which values are not zero (zero needs no detail rungs)."""
        if self.fast:
            return self.mant != 0
        return np.vectorize(lambda m: m != 0, otypes=[bool])(self.mant)

    def most_rungs(self, channel: int) -> int:
        """Intention: the deepest any value in this channel goes — the data's own limit, never a set one."""
        rows = self.depth[int(channel)]
        return int(rows.max()) if rows.size else 0

    def coarse(self) -> np.ndarray:
        """Rung 0: every value against its channel's frame, as a float in (-1/2, 1/2).

        Intention: a smooth whole view. An infinite value sits at the edge on
        its side; a missing number (NaN) sits at 0 and is marked `special`.
        """
        frame = self.frame.reshape((-1,) + (1,) * (self.data.ndim - 1))
        if self.fast:
            view = np.ldexp(self.mant.astype(np.float64), self.expo - frame)
        else:
            view = np.vectorize(lambda m, s: math.ldexp(float(m), int(s)) if m else 0.0,
                                otypes=[np.float64])(self.mant, self.expo - frame)
        if self.data.dtype.kind == "f":
            wide = self.data.astype(np.float64)
            view = np.where(np.isinf(wide), np.sign(wide) * 0.5, view)
        return view

    def _rounded(self, k: int):
        """round(value / 2**frame * RUNG_BASE**k), exactly, for every value.

        Intention: the running whole-number part the k-th rung is taken from.
        """
        frame = self.frame.reshape((-1,) + (1,) * (self.data.ndim - 1))
        shift = self.expo - frame + RUNG_BITS * int(k)
        if not self.fast:
            def one(m, s):
                m, s = int(m), int(s)
                return m << s if s >= 0 else (m + (1 << (-s - 1))) >> -s
            return np.vectorize(one, otypes=[object])(self.mant, shift)
        up = np.clip(shift, 0, 62)
        down = np.clip(-shift, 1, 62)
        left = self.mant << np.where(shift >= 0, up, 0)
        right = (self.mant + (np.int64(1) << (down - 1))) >> down
        right = np.where(-shift > MAX_FAST_BITS + 1, 0, right)
        return np.where(shift >= 0, left, right)

    def digits(self, k: int):
        """Rung k's exact whole-number digit for every value, between -HALF_BASE and HALF_BASE.

        Intention: a value past its own depth has only zero digits left, so
        they are zero, never computed from a shift that could overflow.
        """
        if int(k) < 1:
            raise ValueError("detail rungs start at 1; rung 0 is `coarse`")
        digit = self._rounded(k) - RUNG_BASE * self._rounded(k - 1)
        return np.where(self.depth >= int(k), digit, 0)

    def rung(self, k: int) -> np.ndarray:
        """Intention: rung k as the network reads it — rung 0 the coarse view, every other rung in -1..1."""
        if int(k) == 0:
            return self.coarse()
        return self.digits(k).astype(np.float64) / HALF_BASE

    def rebuild(self) -> np.ndarray:
        """Every value back from its rungs alone, exactly, in its own type.

        Intention: the proof that the ladder loses nothing. Missing numbers
        and infinities are marked `special` and come from the kept data.
        """
        deepest = int(self.depth.max()) if self.depth.size else 0
        whole = np.zeros(self.data.shape, dtype=object)
        for k in range(1, deepest + 1):
            live = self.depth >= k
            step = np.where(live, whole * RUNG_BASE + self.digits(k).astype(object), whole)
            whole = step
        frame = self.frame.reshape((-1,) + (1,) * (self.data.ndim - 1))
        shift = frame - RUNG_BITS * self.depth

        def back(a, s):
            a, s = int(a), int(s)
            if self.data.dtype.kind == "f":
                return math.ldexp(float(a), s) if a else 0.0
            return a << s if s >= 0 else a >> -s
        out = np.vectorize(back, otypes=[object])(whole, shift)
        if self.data.dtype.kind == "f":
            wide = self.data.astype(np.float64)
            out = np.where(self.special, wide, out.astype(np.float64))
            zeros = (self.data == 0)
            out = np.where(zeros, self.data.astype(np.float64), out)
        return out.astype(self.data.dtype)
