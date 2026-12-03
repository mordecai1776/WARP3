# WARP3/projects/behemoth_eye/eye/held_small/patterns/ordered.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/ordered.py
#  Used by   : eye/held_small/patterns/{near_parts,finder}.py;
#              eye/held_small/patterns/tests/.
#  Uses      : numpy.
#  Description:
#    FLOAT VALUES AS WHOLE NUMBERS IN THE SAME ORDER, ONE FOR ONE, AND BACK.
#    The difference between two such numbers is how far apart the two values
#    are in the value's own last places - small for near values whatever
#    their size, and always exact. -0.0 and 0.0 stay two numbers, an
#    infinity stays a number, so nothing is lost either way.
#  User intention (Andrew, 2026-11-13 15:48): "measure differences form
#    those bases" - a difference has to give the value back to the bit; in
#    the value's own last places it always does. BUILD_LOG 1611c.
# ============================================================================
"""Float values as whole numbers in the same order, one for one, and back."""
from __future__ import annotations

import numpy as np

# Intention: the kinds of float this is written for, by the bytes one takes: its bits as a whole number, and its sign.
KINDS = {4: (np.uint32, 1 << 31, np.float32), 2: (np.uint16, 1 << 15, np.float16)}


def ordered(values: np.ndarray) -> np.ndarray:
    """Intention: each float as a whole number; a larger float is a larger number; -0.0 is just under 0.0."""
    bits_as, sign, _ = KINDS[np.asarray(values).dtype.itemsize]
    bits = np.ascontiguousarray(values).view(bits_as).astype(np.int64)
    return np.where(bits >= sign, -1 - (bits - sign), bits)


def unordered(numbers: np.ndarray, width: int = 4) -> np.ndarray:
    """Intention: the exact reverse of `ordered` - the floats, bit for bit."""
    bits_as, sign, float_as = KINDS[int(width)]
    numbers = np.asarray(numbers, dtype=np.int64)
    return np.where(numbers < 0, (-1 - numbers) + sign, numbers).astype(bits_as).view(float_as)
