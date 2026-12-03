# WARP3/projects/behemoth_eye/eye/held_small/patterns/own_width.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/own_width.py
#  Used by   : eye/held_small/patterns/sizes.py (what a table of whole
#              numbers takes this way); eye/held_small/patterns/tests/.
#  Uses      : numpy; (stdlib) struct.
#  Description:
#    WHOLE NUMBERS KEPT EACH AT THE WIDTH IT NEEDS. Differences from a base
#    are mostly nought or small, with a few large ones among them; a lane of
#    the book's set-group form pays for the large ones on every value. Here
#    each number says in two bits how many bytes it has - none, one, two, or
#    all of them - and then has just those. Exact, and its size is known
#    without making it (`size`). A CANDIDATE FORM: proven here, not yet one
#    of the book's numbered forms (eye/held_small/forms.py) - it becomes one
#    when the epochs keep what the patterns find.
#    Measured 2026-11-13 on the Eye's 265,680 kept rows: the differences of
#    the tags half took 6.23 MB set-grouped and 5.57 MB this way.
#  User intention (Andrew, 2026-11-13 15:48): "measure differences form
#    those bases. Then those will have more repeats" - the repeat in a
#    difference is that most of it is nought; this keeps the nought as
#    nothing. BUILD_LOG 1611c.
# ============================================================================
"""Whole numbers kept each at the width it needs: two bits saying how many bytes, then those bytes."""
from __future__ import annotations

import struct

import numpy as np

HEAD = struct.Struct("<QqB")   # how many numbers, the least of them, the bytes of a number kept in full


def _from_nought(numbers: np.ndarray) -> tuple:
    """Intention: the numbers counted up from the least of them (so all are nought or more), and that least."""
    numbers = np.asarray(numbers, dtype=np.int64).ravel()
    least = int(numbers.min()) if numbers.size else 0
    return (numbers - least).astype(np.uint64), least


def _full(up: np.ndarray) -> int:
    """Intention: the bytes the largest of the numbers needs - what a number kept in full takes (three at least, so
    'in full' is always more than two)."""
    most = int(up.max()) if up.size else 0
    return max(3, (max(1, most.bit_length()) + 7) // 8)


def _kinds(up: np.ndarray) -> np.ndarray:
    """Intention: for each number, which width it is kept at - 0 none (it is nought), 1 one byte, 2 two bytes,
    3 in full."""
    return (up > 0).astype(np.uint8) + (up >= 1 << 8) + (up >= 1 << 16)


def size(numbers: np.ndarray) -> int:
    """Intention: the bytes `pack` would take, exactly, without making it."""
    up, _ = _from_nought(numbers)
    kinds = _kinds(up)
    ones, twos, fulls = (int((kinds == k).sum()) for k in (1, 2, 3))
    return HEAD.size + (up.size + 3) // 4 + ones + 2 * twos + _full(up) * fulls


def pack(numbers: np.ndarray) -> bytes:
    """Intention: the numbers as their widths (two bits each, four to a byte) and then three runs of bytes - the
    one-byte numbers in order, the two-byte numbers in order, the numbers kept in full in order."""
    up, least = _from_nought(numbers)
    kinds, full = _kinds(up), _full(up)
    padded = np.zeros((up.size + 3) // 4 * 4, dtype=np.uint8)
    padded[:up.size] = kinds
    four = padded.reshape(-1, 4)
    widths = (four[:, 0] | (four[:, 1] << 2) | (four[:, 2] << 4) | (four[:, 3] << 6)).astype(np.uint8)
    raw = up.astype("<u8").view(np.uint8).reshape(-1, 8)
    runs = [raw[kinds == 1, :1], raw[kinds == 2, :2], raw[kinds == 3, :full]]
    return HEAD.pack(up.size, least, full) + widths.tobytes() + b"".join(np.ascontiguousarray(r).tobytes() for r in runs)


def unpack(kept) -> np.ndarray:
    """Intention: the numbers back, exactly as they were packed (as a flat run; whoever kept them knows their shape)."""
    view = memoryview(kept)
    count, least, full = HEAD.unpack_from(view, 0)
    at = HEAD.size
    widths = np.frombuffer(view, dtype=np.uint8, count=(count + 3) // 4, offset=at)
    at += widths.size
    kinds = np.stack([widths & 3, (widths >> 2) & 3, (widths >> 4) & 3, (widths >> 6) & 3], axis=1).ravel()[:count]
    out = np.zeros((count, 8), dtype=np.uint8)
    for kind, wide in ((1, 1), (2, 2), (3, full)):
        where = np.flatnonzero(kinds == kind)
        out[where, :wide] = np.frombuffer(view, dtype=np.uint8, count=where.size * wide, offset=at).reshape(-1, wide)
        at += where.size * wide
    return out.view("<u8").ravel().astype(np.int64) + least
