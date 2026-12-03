# WARP3/warp2/tags/structure/tests/test_a_float_is_its_three_fields.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/tests/test_a_float_is_its_three_fields.py
#  Used by   : CHECK_FIXES.bat; bench/vm_tests.py.
#  Uses      : warp2/tags/structure/float_fields.py; warp2/tags/structure/{made_of,written}.py; numpy.
#  Description:
#    THAT A FLOAT COMES BACK BIT FOR BIT, AND THAT ITS FIELDS ARE THE RIGHT DECOMPOSITION. The Eye keeps back
#    about 59,426 MB of tensors, so this is the decomposition with the most bytes behind it and it has to be
#    exact for every float there is - the odd ones included, because a weight file holds whatever training put
#    in it. The last test is the one that decided the design: the three fields beat the four byte lanes, and
#    they beat them by enough to matter.
#  User intention (Andrew, 2026-12-01): "we need to use tags like this for all structure types that we can find
#    as well". BUILD_LOG 2487.
# ============================================================================
"""That a float comes back bit for bit from its three fields, and that the fields beat the byte lanes."""
from __future__ import annotations

import numpy as np

from warp2.tags.structure.float_fields import DIGITS, EXPONENT, SIGN, back_together, parts_of, shape_of
from warp2.tags.structure.made_of import Made
from warp2.tags.structure.written import Reading, Writing


def test_how_wide_a_float_is_comes_from_numpy_and_not_from_here():
    """Intention: no width is written down. A kind of float nobody has used here yet still works, and the three
    kinds in use come out as they are defined."""
    assert shape_of("float16") == (16, 5, 10)
    assert shape_of("float32") == (32, 8, 23)
    assert shape_of("float64") == (64, 11, 52)
    for bad in ("int32", "uint8"):
        try:
            shape_of(bad)
        except TypeError as why:
            assert "floating" in str(why)
        else:
            raise AssertionError("%s should have been refused" % bad)


def test_every_float_there_is_comes_back_bit_for_bit():
    """Intention: a weight file holds whatever training put in it - zeros, the smallest numbers there are, the
    largest, and the ones that are not numbers at all. Every one of them has to come back EXACTLY, which for a
    float means bit for bit and not merely equal, because two different bit patterns can both be not-a-number."""
    for dtype in ("float16", "float32", "float64"):
        told = np.finfo(np.dtype(dtype))
        odd = np.array([0.0, -0.0, 1.0, -1.0, told.tiny, -told.tiny, told.max, -told.max,
                        np.inf, -np.inf, np.nan], dtype=dtype)
        back = back_together(parts_of(odd), dtype)
        assert back.view(np.uint8).tolist() == odd.view(np.uint8).tolist()


def test_a_tensor_of_weights_comes_back_bit_for_bit_through_the_coder():
    """Intention: the whole way round - taken apart into its fields, written, read out of the bytes alone, put
    back together, and the same bytes. Nothing is believed about the form until this holds."""
    weights = np.random.default_rng(5).normal(0, 0.05, 4000).astype("float32")
    parts = parts_of(weights)
    writing = Writing(Made(lambda thing: thing))
    for kind, part in parts:
        writing.put(kind, part)
    raw = writing.done()
    reading = Reading(Made(lambda thing: thing), raw)
    got = [(kind, reading.get(kind)) for kind, _part in parts]
    assert got == parts
    assert back_together(got, "float32").view(np.uint8).tolist() == weights.view(np.uint8).tolist()


def test_the_three_fields_beat_the_four_byte_lanes():
    """Intention: THE MEASUREMENT THAT DECIDED THE DESIGN. Read as four byte lanes a float array came to 0.955 of
    raw and lost to zlib's 0.927, because the low bytes of a float are digits and nothing else. Read as its three
    fields it came to 0.867. The sign and the exponent are worth guessing; the digits are not, and 23 random bits
    a number is the floor at about 0.722 for float32 - so most of what there is to get is got."""
    weights = np.random.default_rng(5).normal(0, 0.05, 8000).astype("float32")
    raw = weights.tobytes()

    def written(stream) -> int:
        """Intention: a stream of (kind, part) written, and what it came to."""
        writing = Writing(Made(lambda thing: thing))
        for kind, part in stream:
            writing.put(kind, part)
        return len(writing.done())
    as_fields = written(parts_of(weights))
    as_lanes = written([(("lane", at % 4), raw[at]) for at in range(len(raw))])
    assert as_fields < as_lanes
    assert as_fields / len(raw) < 0.90
    assert as_lanes / len(raw) > 0.94
    # Intention: and nothing lossless can go far below the floor the digits set, so this is near the end of it.
    floor = (23.0 * len(weights) / 8.0) / len(raw)
    assert 0.70 < floor < 0.73 and as_fields / len(raw) < floor * 1.25


def test_the_fields_come_in_the_order_that_lets_the_ways_speak_first():
    """Intention: the sign and the exponent of a weight are worth guessing and come first, so by the time the
    digits are read the ways have already said what they can about the number's size."""
    one = parts_of(np.array([0.25], dtype="float32"))
    assert [kind for kind, _part in one] == [SIGN, EXPONENT, DIGITS]
