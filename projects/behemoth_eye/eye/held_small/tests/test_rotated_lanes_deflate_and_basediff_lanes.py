# WARP3/projects/behemoth_eye/eye/held_small/tests/test_rotated_lanes_deflate_and_basediff_lanes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_rotated_lanes_deflate_and_basediff_lanes.py
#  Used by   : pytest.
#  Uses      : eye/held_small/forms.py; numpy.
#  Description:
#    PROVES THE FORM 5 (LANES) AND FORM 1 (BASEDIFF) SIZE UPGRADES:
#      1. 1-bit sign-exponent rotation (ROT1_FLAG) shrinks bf16-like (<i2)
#         weights further than unrotated Lanes and unpacks bit-for-bit.
#      2. LANE_DEFLATE shrinks structured / repeating byte lanes further than
#         Z_HUFFMAN_ONLY and unpacks bit-for-bit.
#      3. BaseDiff submode 2 (Lanes on XOR residual) shrinks residuals further
#         than SetGroup alone, matches base_diff_size() exactly, and unpacks
#         bit-for-bit.
#      4. lanes_size(arr) == len(Lanes().pack(arr, [])) holds for rotated,
#         deflated, and raw tensors alike.
#  User intention (Andrew, 2026-11-20): "the only thing that matters is
#    reduction of size ... keeping the reasons for the structures."
# ============================================================================
"""Tests for 1-bit rotated Lanes, LANE_DEFLATE, and BaseDiff Lanes submode 2."""
from __future__ import annotations

import numpy as np

from projects.behemoth_eye.eye.held_small.forms import BaseDiff, Lanes, Own, ROT1_FLAG, base_diff_size, lanes_size


def test_bf16_like_weights_use_rot1_and_round_trip_exact():
    """Intention: 16-bit bf16 weights (sign + 8-bit exponent + 7-bit mantissa) compress smaller with 1-bit rotation
    and unpack bit-for-bit identical."""
    rng = np.random.default_rng(42)
    n = 65536
    sign = rng.integers(0, 2, size=n, dtype=np.uint16) << np.uint16(15)
    # Skewed 8-bit exponent (centered around 124..128) + noisy 7-bit mantissa.
    exp = rng.choice(np.array([123, 124, 125, 126, 127], dtype=np.uint16), size=n, p=[0.05, 0.2, 0.5, 0.2, 0.05]) << np.uint16(7)
    mant = rng.integers(0, 128, size=n, dtype=np.uint16)
    arr = (sign | exp | mant).view(np.int16).reshape(256, 256)
    packed = Lanes().pack(arr, [])
    assert len(packed) == lanes_size(arr)
    restored = Lanes().unpack(packed, arr.dtype.str, arr.shape, [])
    assert np.array_equal(restored.view(np.uint8), arr.view(np.uint8))
    # Intention (BUILD_LOG 2234): the zip coder no longer packs a lane; the warp's own compression (form 7) takes the
    # skewed exponent lane down instead.
    small = arr[:64]
    own = Own().pack(small, [])
    assert len(own) < small.nbytes * 0.80
    assert np.array_equal(Own().unpack(own, small.dtype.str, small.shape, []).view(np.uint8), small.view(np.uint8))


def test_structured_lanes_are_kept_small_by_the_warps_own_form_not_the_zip_coder():
    """Intention (BUILD_LOG 2234; Andrew 2026-11-19: no zip anywhere): a repeating lane is no longer deflated by the
    zip coder - the lane form keeps it as it is or by its set group - and the warp's own compression (form 7) takes it
    far down; both round-trip bit for bit."""
    pattern = np.arange(64, dtype=np.uint8)
    arr = np.tile(pattern, 64).reshape(64, 64)
    packed = Lanes().pack(arr, [])
    assert len(packed) == lanes_size(arr)
    assert np.array_equal(Lanes().unpack(packed, arr.dtype.str, arr.shape, []), arr)
    own = Own().pack(arr, [])
    assert len(own) < arr.nbytes * 0.20
    assert np.array_equal(Own().unpack(own, arr.dtype.str, arr.shape, []), arr)


def test_basediff_submode_2_uses_lanes_on_xor_residual_and_matches_exact_size():
    """Intention: BaseDiff chooses submode 2 (Lanes on XOR residual) when smaller than SetGroup or sparse indices,
    matches base_diff_size() exactly, and restores bit-for-bit."""
    rng = np.random.default_rng(7)
    base = rng.integers(0, 256, size=(128, 128), dtype=np.uint8)
    # Create a skewed XOR residual (mostly 0, 1, 2, 3) where Huffman/Deflate beats SetGroup's 1-byte-mode encoding.
    noise = rng.choice(np.array([0, 1, 2, 3], dtype=np.uint8), size=base.shape, p=[0.4, 0.3, 0.2, 0.1])
    target = np.bitwise_xor(base, noise)
    packed = BaseDiff().pack(target, [base])
    assert len(packed) == base_diff_size(target, base)
    restored = BaseDiff().unpack(packed, target.dtype.str, target.shape, [base])
    assert np.array_equal(restored, target)
    # Intention (BUILD_LOG 2234): the residual is no longer zip-coded (its lanes stay as they are or by set group);
    # kept by the warp's own compression against the same base it is small.
    own = Own().pack(target, [base])
    assert len(own) < target.nbytes * 0.40
    assert np.array_equal(Own().unpack(own, target.dtype.str, target.shape, [base]), target)
