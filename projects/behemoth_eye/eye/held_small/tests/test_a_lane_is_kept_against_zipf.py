# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_lane_is_kept_against_zipf.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_lane_is_kept_against_zipf.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/held_small/{zipf_lane,forms,book,smaller_pass,epochs}.py; numpy; pytest.
#  Description:
#    BUILD_LOG 2252: a byte lane kept against Zipf's law adjusted to its own median place - read back exactly, the
#    size known before it is made, the same bits with or without numba; trained-like 16-bit weights kept smaller by
#    form 5 with no zip coder; a form-5 tensor kept that way is not moved to form 7, one kept by the zip coder is.
#  User intention (Andrew, 2026-11-25 00:19: "Zipf's law is the universal average ..."; 17:57: "Yes").
# ============================================================================
"""A lane against Zipf's law, the lane form without zip, and a whole book of weights made smaller in one pass."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

import numpy as np

from behemoth_eye.eye.held_small import zipf_lane
from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.forms import LANE_HEAD, ZIP_WAYS, Lanes, _huffman, uses_zip
from behemoth_eye.eye.held_small.smaller_pass import SmallerPass


def _bf16(seed: int, n: int = 50_000) -> np.ndarray:
    """Intention: trained-like bf16 weights, kept as their 16 bits (as the house keeps them)."""
    w = (np.random.default_rng(seed).standard_normal(n) * 0.02).astype(np.float32)
    return (w.view(np.uint32) >> 16).astype(np.uint16).view(np.int16).reshape(250, -1)


def test_a_lane_reads_back_exactly_and_its_size_is_known_first():
    for seed in range(3):
        lane = np.ascontiguousarray(_bf16(seed).view(np.uint8).reshape(-1, 2)[:, 1])
        counts = np.bincount(lane, minlength=256)
        kept = zipf_lane.pack(lane, counts)
        assert len(kept) == zipf_lane.size_of(counts) < lane.size
        assert np.array_equal(zipf_lane.unpack(kept), lane)
    one = np.full(1000, 7, dtype=np.uint8)
    assert np.array_equal(zipf_lane.unpack(zipf_lane.pack(one, np.bincount(one, minlength=256))), one)


def test_the_same_bits_with_or_without_numba():
    lane = np.ascontiguousarray(_bf16(5).view(np.uint8).reshape(-1, 2)[:, 1])
    order, c = zipf_lane.ranked(np.bincount(lane, minlength=256))
    lengths = zipf_lane.lengths_of(zipf_lane.shares(c.size, zipf_lane.medians_of(c)))
    codes, by_code, first, many, start = zipf_lane.canonical(lengths)
    rank_of = np.zeros(256, dtype=np.int64)
    rank_of[order.astype(np.int64)] = np.arange(order.size)
    ranks = rank_of[lane]
    plain = zipf_lane._write_py(ranks, codes, lengths)
    assert zipf_lane._write(ranks, codes, lengths) == plain
    data = np.frombuffer(plain, dtype=np.uint8)
    assert np.array_equal(zipf_lane._read_py(data, ranks.size, first, many, start, by_code), ranks)
    assert np.array_equal(zipf_lane._read(data, ranks.size, first, many, start, by_code), ranks)


def test_weights_are_kept_smaller_with_no_zip_and_only_zip_kept_ones_are_taken_up_again():
    values = _bf16(9)
    kept = Lanes().pack(values, [])
    assert len(kept) < values.nbytes * 0.8 and not uses_zip(kept)
    assert np.array_equal(Lanes().unpack(kept, values.dtype.str, values.shape, []), values)
    lane = np.ascontiguousarray(values.view(np.uint8))
    zipped = LANE_HEAD.pack(1, lane.size) + LANE_HEAD.pack(ZIP_WAYS[0], len(_huffman(lane))) + _huffman(lane)
    assert uses_zip(zipped)


def test_a_book_of_weights_is_made_smaller_in_one_pass(tmp_path):
    book = TensorBook(tmp_path / "book")
    held = {}
    for k in range(6):
        values = _bf16(20 + k)
        place = book.place(values)
        book.hold([place[0]])
        held[bytes(place[0])] = values
    said = SmallerPass(book, "weights", say=lambda line: None).run()
    assert said["smaller"] == 6 and said["bytes_after"] < said["bytes_before"]
    for tag, values in held.items():
        assert int(book.where(tag)[6]) == Lanes.number
        assert np.array_equal(book.get(tag), values)
    book.close()
