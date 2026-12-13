# WARP3/projects/behemoth_eye/eye/held_small/tests/test_zipf_read_ranks_use_one_byte_each.py
# Pathway   : Zipf lane and ratio-set unpacking.
# Used by   : pytest and CHECK_FIXES.bat.
# Uses      : held_small.zipf_lane, ratio_set, PictureForm, numpy, pytest.
# Description: decoded byte-alphabet ranks stay exact at rank255 and use one byte per symbol.
# User intention: Andrew's "We need to make space" (2026-11-25); preserve exact kept weights.
import numpy as np
import pytest
from behemoth_eye.eye.held_small import zipf_lane as z


@pytest.mark.parametrize('distinct', [1, 2, 256])
def test_decoded_ranks_fit_one_byte_without_changing_the_lane(distinct):
    """Intention: both readers decode every byte rank exactly without an eight-byte temporary per symbol."""
    lane = np.tile(np.arange(distinct, dtype=np.uint8), 3)
    counts = np.bincount(lane, minlength=256)
    order, ranked_counts = z.ranked(counts)
    lengths = z.lengths_of(z.shares(distinct, z.medians_of(ranked_counts)))
    codes, by_code, first, many, start = z.canonical(lengths)
    rank_of = np.zeros(256, dtype=np.int64)
    rank_of[order.astype(np.int64)] = np.arange(distinct)
    expected = rank_of[lane]
    data = np.frombuffer(z._write(expected, codes, lengths), dtype=np.uint8)
    for reader in [z._read_py, z._read]:
        decoded = reader(data, len(lane), first, many, start, by_code)
        assert np.array_equal(decoded, expected)
        assert decoded.dtype == np.uint8
        assert decoded.nbytes == len(lane)
        assert np.array_equal(order[decoded], lane)
    assert np.array_equal(z.unpack(z.pack(lane, counts)), lane)


@pytest.mark.parametrize('distinct', [257, 1024])
def test_shared_rank_reader_preserves_larger_ratio_set_alphabets(distinct):
    """Intention: ratio_set shares the reader and can have more than 256 ranks; those must never wrap to bytes."""
    expected = np.tile(np.arange(distinct, dtype=np.int64), 2)
    lengths = z.lengths_of(np.ones(distinct))
    codes, by_code, first, many, start = z.canonical(lengths)
    data = np.frombuffer(z._write(expected, codes, lengths), dtype=np.uint8)
    for reader in [z._read_py, z._read]:
        decoded = reader(data, len(expected), first, many, start, by_code)
        assert np.array_equal(decoded, expected)
        assert decoded.dtype == np.int64
    from warp2.tags.dehydrated.ratio_set import kept, back
    assert back(kept(expected.tolist())) == expected.tolist()


def test_picture_changes_round_trip_with_more_than_a_byte_alphabet():
    """Intention: the picture-learning caller keeps arbitrary change values exactly through the shared decoder."""
    from behemoth_eye.eye.made_of.picture_changes import PictureForm
    picture = np.random.default_rng(714).integers(0, 256, size=(24, 24, 3), dtype=np.uint8)
    assert np.array_equal(PictureForm.read(PictureForm.write(picture)), picture)
