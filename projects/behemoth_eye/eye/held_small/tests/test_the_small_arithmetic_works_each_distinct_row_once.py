# WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_small_arithmetic_works_each_distinct_row_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_small_arithmetic_works_each_distinct_row_once.py
#  Used by   : pytest.
#  Uses      : eye/held_small/small_math/{rows,linear,layers}.py,
#              eye/held_small/{book,forms}.py; numpy, torch.
#  Description:
#    Proves, on weights made here with repeated rows:
#      - a weight as its distinct rows is made whole again bit for bit
#        (full, half and double fractions; a weight of three dimensions);
#      - a layer's multiply on the distinct rows gives the numbers the whole
#        weight gives (to the rounding of the last digit), with and without
#        a bias, for one input and for a batch of sequences - and the tally
#        says only the distinct rows were worked;
#      - a table's look-up on the kept rows is exact;
#      - the layer and the table that hold their weight in the small form
#        answer as the ordinary ones do, move and change kind as modules do,
#        and count it when a part asks them for the whole weight;
#      - the form is made straight from what the tensor book keeps (form 4),
#        a half-fraction kind the book keeps as whole numbers included.
#  User intention (Andrew, 2026-11-11 17:59): "The machinery for tensors is
#    not made for these compressed forms ... making our own to try to take
#    advantage of its dehydrated form". 2026-11-13 10:06: "build something
#    for that just to have something in place". BUILD_LOG 1600c.
# ============================================================================
"""Intention: the arithmetic on distinct rows gives the whole weight's answers and works each distinct row once."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.book import TensorBook  # noqa: E402
from behemoth_eye.eye.held_small.forms import Rows  # noqa: E402
from behemoth_eye.eye.held_small.small_math import linear as worked  # noqa: E402
from behemoth_eye.eye.held_small.small_math.layers import SmallEmbedding, SmallLinear  # noqa: E402
from behemoth_eye.eye.held_small.small_math.rows import SmallRows  # noqa: E402


def _weight(rows: int = 40, wide: int = 24, different: int = 5, kind=torch.float32) -> torch.Tensor:
    """Intention: a weight of `rows` rows of which `different` are different, the same every run."""
    made = torch.Generator().manual_seed(11)
    base = torch.randn(different, wide, generator=made)
    return base[torch.arange(rows) % different].to(kind).contiguous()


@pytest.mark.parametrize("kind", [torch.float32, torch.float16, torch.bfloat16, torch.float64])
def test_a_weight_as_its_distinct_rows_is_made_whole_bit_for_bit(kind):
    """Intention: forty rows of five kinds are held as five rows; made whole they are the same weight."""
    whole = _weight(kind=kind)
    small = SmallRows.of(whole)
    assert (small.rows, small.distinct) == (40, 5) and small.kept.dtype == kind
    assert torch.equal(small.whole(), whole) and small.whole().dtype == kind
    filters = torch.arange(2 * 3 * 4, dtype=torch.float32).reshape(2, 3, 4)[[1, 0, 1, 1]].contiguous()
    again = SmallRows.of(filters)
    assert again.distinct == 2 and torch.equal(again.whole(), filters)
    with pytest.raises(ValueError):
        SmallRows.of(torch.arange(6.0))


def test_a_layers_multiply_on_distinct_rows_gives_the_whole_weights_numbers():
    """Intention: each distinct row is multiplied once and its answer put in every place it stands - the same
    numbers as the whole weight gives, and the tally says five rows were worked for forty asked."""
    whole = _weight()
    small = SmallRows.of(whole)
    bias = torch.linspace(-1.0, 1.0, 40)
    for inputs in (torch.randn(24), torch.randn(7, 24), torch.randn(3, 6, 24)):
        before = worked.TALLY.said()
        got = worked.linear(inputs, small, bias)
        want = torch.nn.functional.linear(inputs, whole, bias)
        assert got.shape == want.shape and torch.allclose(got, want, rtol=1e-5, atol=1e-6)
        assert torch.allclose(worked.linear(inputs, small), torch.nn.functional.linear(inputs, whole), rtol=1e-5, atol=1e-6)
        after = worked.TALLY.said()
        assert after["calls"] - before["calls"] == 2
        assert after["rows_asked"] - before["rows_asked"] == 80 and after["rows_worked"] - before["rows_worked"] == 10


def test_a_tables_look_up_on_the_kept_rows_is_exact():
    """Intention: the vector for each id is the kept row it stands for - the very numbers the whole table gives."""
    whole = _weight(rows=30, wide=8, different=4)
    small = SmallRows.of(whole)
    ids = torch.tensor([[0, 1, 2, 29], [4, 4, 17, 3]])
    assert torch.equal(worked.embedding(ids, small), torch.nn.functional.embedding(ids, whole))


def test_the_small_layer_and_table_answer_as_the_ordinary_ones_do():
    """Intention: put in the place of an ordinary layer and table, they give the same answers; they move and change
    kind as modules do; and a part that asks for the whole weight gets it, counted."""
    whole = _weight()
    ordinary = torch.nn.Linear(24, 40)
    with torch.no_grad():
        ordinary.weight.copy_(whole)
    layer = SmallLinear(SmallRows.of(whole), ordinary.bias)
    inputs = torch.randn(5, 24)
    assert (layer.in_features, layer.out_features) == (24, 40)
    assert torch.allclose(layer(inputs), ordinary(inputs), rtol=1e-5, atol=1e-6)
    assert set(layer.state_dict()) == {"bias", "kept", "where"} and layer.kept.shape == (5, 24)
    made_whole = worked.TALLY.made_whole
    assert torch.equal(layer.weight, whole) and worked.TALLY.made_whole == made_whole + 1
    doubled = layer.to(torch.float64)
    assert doubled.kept.dtype == torch.float64 and doubled.where.dtype == torch.int64
    assert torch.allclose(doubled(inputs.double()), ordinary.double()(inputs.double()))
    table = SmallEmbedding(SmallRows.of(_weight(rows=30, wide=8, different=4)), padding_idx=0)
    ids = torch.tensor([[1, 2, 3], [29, 0, 5]])
    assert (table.num_embeddings, table.embedding_dim) == (30, 8)
    assert torch.equal(table(ids), torch.nn.functional.embedding(ids, _weight(rows=30, wide=8, different=4)))
    assert torch.equal(table.weight, _weight(rows=30, wide=8, different=4))
    plain = SmallLinear(SmallRows.of(whole))
    assert plain.bias is None and torch.allclose(plain(inputs), torch.nn.functional.linear(inputs, whole), rtol=1e-5, atol=1e-6)


def test_the_form_is_made_straight_from_what_the_book_keeps(tmp_path):
    """Intention: a tensor the book keeps as rows (form 4) is handed on as its kept rows and places - nothing is made
    whole on the way - and works the same; a half-fraction kind the book keeps as whole numbers is given its kind."""
    book = TensorBook(tmp_path / "book")
    try:
        whole = _weight()
        place = book.place(whole.numpy())
        assert book.parts_at(place) is None, "kept whole: it has no parts yet"
        assert book.upgrade(place[0], Rows.number, ()) is not None
        distinct, where = book.parts_at(place)
        small = SmallRows.from_parts(distinct, where, whole.shape)
        assert small.distinct == 5 and torch.equal(small.whole(), whole)
        inputs = torch.randn(4, 24)
        assert torch.allclose(worked.linear(inputs, small), torch.nn.functional.linear(inputs, whole), rtol=1e-5, atol=1e-6)
        half = _weight(kind=torch.bfloat16)
        as_kept = half.view(torch.int16).numpy()
        spot = book.place(as_kept)
        assert book.upgrade(spot[0], Rows.number, ()) is not None
        distinct, where = book.parts_at(spot)
        back = SmallRows.from_parts(distinct, where, half.shape, torch.bfloat16)
        assert back.kept.dtype == torch.bfloat16 and torch.equal(back.whole(), half)
    finally:
        book.close()
