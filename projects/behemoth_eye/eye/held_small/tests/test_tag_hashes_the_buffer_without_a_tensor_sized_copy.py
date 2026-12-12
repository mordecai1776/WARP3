# WARP3/projects/behemoth_eye/eye/held_small/tests/test_tag_hashes_the_buffer_without_a_tensor_sized_copy.py
# Pathway: projects/behemoth_eye/eye/held_small/tests/test_tag_hashes_the_buffer_without_a_tensor_sized_copy.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: held_small.book.tag_of; numpy, hashlib, tracemalloc, pytest.
# Description: preserve every tag byte while avoiding the full-size bytes temporaries
# that failed train_pairs 25946 in book.tag_of.
# User intention: authorized bounded WARP3 fixes; preserve stored data and active work.
"""Tensor tags retain the old digest without duplicating a contiguous tensor."""
import hashlib
import tracemalloc

import numpy as np
import pytest

from projects.behemoth_eye.eye.held_small.book import tag_of


@pytest.mark.parametrize("values", [
    np.array(1.25), np.empty((0, 3)), np.array([True, False]),
    np.arange(24, dtype=np.float32).reshape(4, 6).T,
    np.arange(24, dtype=np.int64)[::-2],
    np.array([1, 2, 3], dtype=">i4"),
    np.array([0.0, -0.0, np.nan, np.inf], dtype=np.float64),
    np.array([1 + 2j, -3j], dtype=np.complex128),
])
def test_tag_matches_the_existing_bytes_formula(values):
    """Intention: old stored identities survive scalar, empty, strided and typed values."""
    head = f"{values.dtype.str}|{','.join(map(str, values.shape))}|".encode()
    expected = hashlib.blake2b(head + np.ascontiguousarray(values).tobytes(), digest_size=16).digest()
    assert tag_of(values) == expected


def test_contiguous_tag_does_not_allocate_another_tensor():
    """Intention: hashing a 16 MiB contiguous tensor needs less than half its size in temporary memory."""
    values = np.arange(2**21, dtype=np.float64)
    tracemalloc.start()
    try:
        tag_of(values)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < values.nbytes // 2
