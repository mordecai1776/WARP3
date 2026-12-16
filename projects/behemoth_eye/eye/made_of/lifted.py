# WARP3/projects/behemoth_eye/eye/made_of/lifted.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/lifted.py
#  Used by   : eye/made_of/whole_tags.py (the bands a whole array holds at each scale);
#              eye/made_of/tests/test_an_array_is_split_into_bands_that_come_back_exactly.py.
#  Uses      : numpy only.
#  Description:
#    AN ARRAY SPLIT INTO ITS BANDS, EXACTLY. Integer lifting - the reversible wavelet of lossless JPEG2000 - with
#    whole numbers only:
#        d = x1 - x0            the difference between neighbours, which is the fine band
#        s = x0 + (d >> 1)      their average, which is the coarse band
#    and back: x0 = s - (d >> 1), x1 = x0 + d. The coarse band is split again while it has pairs - how many scales
#    is the array's own length, not a number set here. The bands together hold the same count of numbers as the
#    array and the array comes back from them BIT FOR BIT, so a measure taken from them is a measure of the array
#    itself (Andrew, 2026-11-28: "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE WHY ELSE HAVE THE FIRST
#    PART"). Measured 2026-12-15 (BUILD_LOG 2999) on 197 real sound clips: web tags over each band on its own said
#    the label as well as a plain known way does (8 of 50, where the waveform's own web tags said 6) and the form
#    came out smaller.
#  User intention (Andrew, 2026-12-16 14:33): "it might be the tag system for the modalities other than text";
#    (2026-12-08 23:47): "We need to set dehydration as a universal input".
# ============================================================================
"""An array split into its bands by integer lifting, and put back exactly."""
from __future__ import annotations

import numpy as np


def _one(values: np.ndarray) -> tuple:
    """Intention: one level - the low band and the high band of this run, and the odd value left over if any."""
    pairs = values.size - (values.size % 2)
    even = values[0:pairs:2].astype(np.int64)
    odd = values[1:pairs:2].astype(np.int64)
    high = odd - even
    low = even + (high >> 1)
    return low, high, values[pairs:].astype(np.int64)


def bands(values, levels: int = 0) -> list:
    """Intention: the signal as its bands, coarsest last: [high at the finest scale, ..., the lowest low band].
    `levels` 0 means as many as the data has pairs for."""
    out, low = [], np.asarray(values).astype(np.int64).ravel()
    made = 0
    while low.size > 1 and (levels <= 0 or made < levels):
        low, high, odd = _one(low)
        out.append((high, odd))
        made += 1
    return out, low


def back(made: tuple) -> np.ndarray:
    """Intention: the signal again from its bands - the same numbers it was made of."""
    out, low = made
    for high, odd in reversed(out):
        even = low[:high.size] - (high >> 1)
        values = np.empty(high.size * 2 + odd.size, dtype=np.int64)
        values[0:high.size * 2:2] = even
        values[1:high.size * 2:2] = even + high
        if odd.size:
            values[high.size * 2:] = odd
        low = values
    return low


def laid_out(values, levels: int = 0) -> np.ndarray:
    """Intention: the bands as ONE array to dehydrate - every high band finest first, then the lowest low band.
    The count of numbers is the signal's own."""
    made, low = bands(values, levels)
    parts = [high for high, _odd in made] + [odd for _high, odd in made if odd.size] + [low]
    return np.concatenate(parts).astype(np.int64)
