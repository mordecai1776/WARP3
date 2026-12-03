# WARP3/warp2/tags/structure/float_fields.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/float_fields.py
#  Used by   : bench/float_fields_bench.py (what it is worth on the Eye's own kept-back tensors);
#              warp2/tags/structure/tests/test_a_float_is_its_three_fields.py.
#  Uses      : (stdlib) nothing of the warp - numpy only, so it can be used anywhere a tensor is.
#  Description:
#    A FLOATING NUMBER AS THE THREE FIELDS IT IS MADE OF - its sign, its exponent, and its digits. The next
#    structure type after a web tag and a record entry, and the one with the most bytes behind it: the Eye keeps
#    back about 59,426 MB of tensors.
#    WHY THE FIELDS AND NOT THE BYTES. Measured 2026-12-01 on bell-shaped float32 the shape real weights are:
#    read as four BYTE LANES the fields form came to 0.955 of raw and did worse than zlib's 0.927, because the
#    low bytes of a float are a mix of digits and nothing else; read as the THREE FIELDS it came to 0.867, which
#    beats zlib by six points. The exponent of small weights has about 2.5 bits of spread over 18 values and the
#    sign has one; the digits are genuinely random, and 23 random bits a number IS THE FLOOR - about 0.722 of
#    raw for float32. So 0.867 is most of what there is to get, and nothing lossless will do much better.
#    NOT A LOSS ANYWHERE. Every bit of the number goes in and comes back; this is a different way of saying the
#    same number, not a smaller number.
#  User intention (Andrew, 2026-12-01): "we need to use tags like this for all structure types that we can find
#    as well"; and his standing rule that the Eye's kept-back forms are the thing to get small. BUILD_LOG 2487.
# ============================================================================
"""A floating number as its three fields - sign, exponent, digits - each its own kind."""
from __future__ import annotations

import numpy as np

SIGN = "the sign"
EXPONENT = "the exponent"
DIGITS = "the digits"


def shape_of(dtype) -> tuple:
    """Intention: how wide a float of this kind is, and how many bits its exponent and its digits take - asked of
    numpy, so a kind of float nobody has used here yet still works and no width is written down."""
    held = np.dtype(dtype)
    if held.kind != "f":
        raise TypeError("not a floating kind: %r" % (held,))
    told = np.finfo(held)
    digits = int(told.nmant)
    exponent = int(held.itemsize) * 8 - digits - 1
    return int(held.itemsize) * 8, exponent, digits


def as_whole(column) -> tuple:
    """Intention: a float array seen as the whole numbers its bits spell, which is the only way to take a float
    apart without losing anything. The array is not copied for this - it is the same bytes read another way."""
    held = np.ascontiguousarray(column)
    width, exponent, digits = shape_of(held.dtype)
    return held.view(np.dtype(f"<u{width // 8}")).ravel(), exponent, digits


def parts_of(column) -> list:
    """Intention: the (kind, part) pairs a float array is made of - sign, exponent and digits for each number, in
    that order, each in its own kind so the ways only ever compare like with like.

    The order matters: the sign and the exponent of a weight are worth guessing and come first, so by the time
    the digits are read the ways have already said what they can about the number's size.
    """
    whole, exponent, digits = as_whole(column)
    mask = (1 << digits) - 1
    out = []
    for number in whole.tolist():
        out.append((SIGN, int(number >> (exponent + digits))))
        out.append((EXPONENT, int((number >> digits) & ((1 << exponent) - 1))))
        out.append((DIGITS, int(number & mask)))
    return out


def back_together(parts, dtype, shape=None) -> np.ndarray:
    """Intention: the same array again from its fields - the proof that nothing was lost, and the only way the
    form is allowed to be believed.

    `shape` gives it back in the shape it had. Without it the array comes back flat, which is what `parts_of`
    saw: a comparison that forgets this reads a flat array against a shaped one and says they differ when every
    bit of them is the same. That happened the first time this was run on the Eye's own tensors.
    """
    width, exponent, digits = shape_of(dtype)
    held = []
    for at in range(0, len(parts), 3):
        sign = parts[at][1]
        power = parts[at + 1][1]
        rest = parts[at + 2][1]
        held.append((sign << (exponent + digits)) | (power << digits) | rest)
    whole = np.asarray(held, dtype=np.dtype(f"<u{width // 8}"))
    back = whole.view(np.dtype(dtype))
    if shape is None:
        return back
    return back.reshape(tuple(int(one) for one in shape))
