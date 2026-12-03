# WARP3/warp2/number_mine/ways.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/ways.py
#  Used by   : warp2/number_mine/mine.py; tests.
#  Uses      : warp2/number_mine/settings.py; numpy; stdlib itertools, math.
#  Description:
#    THE WAYS A NUMBER IS READ FROM THE BOXES. From any row taken as the start, whole boxes are
#    read down the run: which columns (any pick of the three, or a slant to the right or left),
#    on which rows (a repeating 4-row pattern, or every third row), and in which order (rows down
#    or up, boxes left to right or right to left, row by row or column by column). Which boxes
#    are read sets the size of the number; the order only changes which number it is. For every
#    start row and every pick of boxes this gives the shortest read whose number is at least
#    `gain` times the size of what it takes to make it; every longer read from the same start
#    pays as well.
#  User intention (Andrew, 2026-11-17 16:51):
#    "It should use every check all ways and simple patterns that can be used to make the number
#    from the boxes."
# ============================================================================
"""Every simple way of reading a number from the boxes, and the shortest read that pays from each start row."""
from __future__ import annotations

import itertools
import math

import numpy as np

from warp2.number_mine.settings import NAME_DIGITS

_PICKS = [tuple(1 if c in cols else 0 for c in range(3)) for n in (1, 2, 3) for cols in itertools.combinations(range(3), n)]
_PERIOD = 12                                               # the shortest length both the 4-row patterns and the 3-row slants repeat in
_SLANTS = [[[1 if c == (place * step) % 3 else 0 for c in range(3)] for place in range(_PERIOD)] for step in (1, 2)]   # right, left
_COLUMNS = np.array([[pick] * _PERIOD for pick in _PICKS] + _SLANTS, dtype=np.int64)
_ROWS = np.array([list(mask) * (_PERIOD // 4) for mask in itertools.product((0, 1), repeat=4) if any(mask)] + [[1, 0, 0] * (_PERIOD // 3)], dtype=np.int64)
_WEIGHT = (_COLUMNS[:, None, :, :] * _ROWS[None, :, :, None]).reshape(-1, _PERIOD, 3).transpose(1, 0, 2)   # [place in the pattern, pick, column]

ORDERS = 8
PICKS = _WEIGHT.shape[1]
WAY_DIGITS = math.log10(PICKS * ORDERS)


def pay_stops(lengths: np.ndarray, seed_digits: int, gain: int) -> np.ndarray:
    """Intention: [start row, pick of boxes] -> how many rows the shortest read that pays runs (0 = none pays before the blowout).
    A read costs the seed, the combination of settings, the start row, the way, and how many rows it runs."""
    rows = lengths.shape[0]
    out = np.zeros((rows, PICKS), dtype=np.uint16)
    start_digits = np.array([len(str(s)) if s else 0 for s in range(rows)], dtype=np.float64)
    fixed = 3 * seed_digits + NAME_DIGITS + WAY_DIGITS
    for phase in range(_PERIOD):                           # starts that sit at the same place in the repeating patterns
        starts = np.arange(phase, rows, _PERIOD)
        if not starts.size:
            continue
        weight = _WEIGHT[(np.arange(rows) - phase) % _PERIOD]
        made = np.cumsum(sum(lengths[:, column, None] * weight[:, :, column] for column in range(3)), 0)   # one column at a time: less held at once
        before = np.where(starts[:, None] > 0, made[np.maximum(starts - 1, 0)], 0)
        best = np.zeros((starts.size, PICKS), dtype=np.int64)
        span_digits = 1
        while 10 ** (span_digits - 1) <= rows and not best.all():
            need = before + np.ceil(gain * (fixed + start_digits[starts] + span_digits))[:, None]
            for pick in range(PICKS):
                open_ = best[:, pick] == 0
                if not open_.any():
                    continue
                at = np.searchsorted(made[:, pick], need[open_, pick])
                span = at - starts[open_] + 1
                good = (at < rows) & (span >= 10 ** (span_digits - 1)) & (span < 10 ** span_digits)
                best[np.flatnonzero(open_)[good], pick] = span[good]
            span_digits += 1
        out[starts] = best
    return out
