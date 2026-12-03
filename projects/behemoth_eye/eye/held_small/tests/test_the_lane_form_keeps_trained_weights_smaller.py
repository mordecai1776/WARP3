# WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_lane_form_keeps_trained_weights_smaller.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_lane_form_keeps_trained_weights_smaller.py
#  Used by   : pytest.
#  Uses      : eye/held_small/{book,epochs,forms}.py; numpy.
#  Description:
#    Proves (BUILD_LOG 1612c):
#      - the lane form (form 5) gives back every tensor bit for bit - every
#        width of value, empty, one value, all one byte, noise, weights;
#      - `lanes_size` is exactly what packing gives;
#      - it is never more than the set-group form by more than the bytes
#        that say how each lane is kept, and on weights shaped like trained
#        ones (small values around nought) it is far smaller;
#      - an epoch tries it before the set-group form, keeps it only on a
#        gain, and a tensor it keeps reads back the same from the book;
#      - a tensor of noise is measured and never made;
#      - a tensor already in another form is taken to the lane form by the
#        book's own upgrade when that is smaller, and still reads back.
#  User intention (Andrew, 2026-11-13 16:59): "try to get in place the
#    provable best and don't forget to look for where the part or idea is in
#    current research". BUILD_LOG 1612c.
# ============================================================================
"""The lane form gives every value back; trained weights are kept smaller by the warp's own form (BUILD_LOG 2234)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.book import TensorBook  # noqa: E402
from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs  # noqa: E402
from behemoth_eye.eye.held_small.forms import (LANE_HEAD, Lanes, Own, SetGroup, lanes_size,  # noqa: E402
                                               set_group_size)


def _weights(count: int, kind: str, seed: int = 1) -> np.ndarray:
    """Intention: values like a trained model's - small, around nought - in the kind asked for (bf16 as its two bytes)."""
    values = np.random.default_rng(seed).standard_normal(count).astype(np.float32) * 0.02
    if kind == "bf16":
        return (values.view(np.uint32) >> 16).astype(np.uint16).view("<i2")
    return values.astype(kind)


def _kinds() -> list:
    """Intention: every way a lane can come out - empty, one value, all one byte, noise, weights - in every width."""
    chance = np.random.default_rng(5)
    made = [np.empty((0, 4), dtype=np.float32), np.array(3.5), np.zeros((3, 40), dtype=np.uint8),
            np.full(70000, 9, dtype=np.uint8), chance.integers(0, 256, size=9000, dtype=np.uint8).view("<f2")]
    for kind in ("bf16", "<f2", "<f4", "<f8"):
        made.extend([_weights(1, kind), _weights(777, kind), _weights(300_000, kind)])
    return made


@pytest.mark.parametrize("values", _kinds(), ids=lambda v: f"{v.dtype.str}-{v.size}")
def test_the_lane_form_gives_every_tensor_back_and_its_size_is_known(values):
    """Intention: packed and back bit for bit; the size measured before is the size made."""
    kept = Lanes().pack(values, [])
    assert len(kept) == lanes_size(values)
    back = Lanes().unpack(kept, values.dtype.str, values.shape, [])
    assert back.shape == values.shape and back.tobytes() == np.ascontiguousarray(values).tobytes()
    width = max(1, values.dtype.itemsize)
    assert len(kept) <= set_group_size(values) + LANE_HEAD.size * (width + 1)


def test_trained_weights_are_far_smaller_in_the_warps_own_form_than_in_set_groups():
    """Intention: the reason for a lane form - the exponent byte of a trained weight is skewed. Since BUILD_LOG 2234 it
    is the warp's own compression (form 7) that codes it, not the zip coder (Andrew 2026-11-19: no zip anywhere)."""
    for kind in ("bf16", "<f4"):
        values = _weights(8_000, kind)
        own = len(Own().pack(values, []))
        assert own < set_group_size(values) < values.nbytes


def test_an_epoch_keeps_weights_in_the_warps_own_form_and_measures_noise_without_making_anything(tmp_path):
    """Intention: weights are taken to form 7 and read back the same; noise is measured, not made, and noted."""
    book = TensorBook(tmp_path / "book")
    try:
        weights = _weights(20_000, "bf16").reshape(100, 200)
        noise = np.random.default_rng(9).integers(0, 256, size=(64, 128), dtype=np.uint8).view("<f2")
        w_place, n_place = book.place(weights), book.place(noise)
        said = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=120.0, room=lambda: 10**9).run_epoch()
        assert said["by_form"][Own.number] == 1 and said["upgraded"] == 1
        assert int(book.where(w_place[0])[6]) == Own.number and int(book.where(n_place[0])[6]) == 0
        assert book.get(w_place[0]).tobytes() == weights.tobytes() and book.at(w_place).tobytes() == weights.tobytes()
        assert book.at(n_place).tobytes() == noise.tobytes() and said["left_to_try"] == 0
    finally:
        book.close()


def test_a_tensor_in_another_form_is_taken_to_lanes_by_the_books_upgrade(tmp_path):
    """Intention: what is already kept is gone over too (Andrew 16:23) - a set-group tensor becomes form 5 when that
    is smaller, and reads back the same."""
    book = TensorBook(tmp_path / "book")
    try:
        weights = _weights(120_000, "bf16")
        weights[::7] = 0                      # enough repeats that the set-group form gains a little first
        place = book.place(weights)
        assert book.upgrade(place[0], SetGroup.number, ()) is not None
        was = int(book.where(place[0])[3])
        row = book.upgrade(place[0], Lanes.number, ())
        assert row is not None and int(row[3]) < was and int(row[6]) == Lanes.number
        assert book.get(place[0]).tobytes() == weights.tobytes()
    finally:
        book.close()
