# WARP3/projects/behemoth_eye/pairs/tests/test_examples_are_held_once_in_memory.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_examples_are_held_once_in_memory.py
#  Used by   : pytest.
#  Uses      : pairs/kept_once.py (KeptOnce, KEPT, aside, tag_of),
#              pairs/pop_pair.py (PopPair.restore), pairs/pop_net.py
#              (PopNet.restore), pairs/fronts.py; torch.
#  Description:
#    Proves:
#      - `same` hands back the one tensor already held with the same kind,
#        shape and values, counts it and the bytes not held twice; tensors
#        that differ in kind, shape or one value stay apart; a tensor that
#        learns, and anything that is not a tensor, is handed back as it is;
#      - it holds a tensor only while something uses it;
#      - a pair brought back twice from what was kept (as two pairs that set
#        the same pieces aside are) holds each set-aside input and each
#        held-back example as ONE tensor, its two networks share the inputs
#        they both hold back, and the pair answers exactly as before.
#  User intention (Andrew, 2026-11-13 10:06): "it should have been part of
#    something greater that allowed the models to be used in a dehydrated
#    form ... build something for that just to have something in place".
#    Measured the same day: the pairs' kept examples point at 1,269 MB of
#    tensors of which 515 MB are distinct. BUILD_LOG 1600c.
# ============================================================================
"""Intention: each distinct example tensor is in memory once, however many pairs keep it."""
from __future__ import annotations

import gc
import io
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs import PopPair  # noqa: E402
from behemoth_eye.pairs import kept_once  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR, named_vector  # noqa: E402


def test_the_same_values_are_handed_back_as_the_one_tensor_already_held():
    """Intention: a second tensor with the same kind, shape and values is the first one; any difference keeps
    them apart; what learns or is not a tensor is left alone."""
    kept = kept_once.KeptOnce()
    first = torch.arange(12, dtype=torch.float32).reshape(3, 4)
    assert kept.same(first) is first
    again = torch.arange(12, dtype=torch.float32).reshape(3, 4)
    assert kept.same(again) is first and kept.same(first) is first
    assert kept.said() == {"asked": 3, "again": 1, "megabytes_not_held_twice": round(48 / 2**20, 3)}
    other_shape = torch.arange(12, dtype=torch.float32).reshape(4, 3)
    other_kind = torch.arange(12, dtype=torch.float64).reshape(3, 4)
    other_value = again.clone()
    other_value[2, 3] = -1.0
    for other in (other_shape, other_kind, other_value):
        assert kept.same(other) is other
    assert kept_once.tag_of(first) == kept_once.tag_of(again) != kept_once.tag_of(other_value)
    learns = torch.nn.Parameter(first.clone())
    wants_grad = first.clone().requires_grad_(True)
    assert kept.same(learns) is learns and kept.same(wants_grad) is wants_grad
    assert kept.same("not a tensor") == "not a tensor" and kept.same(None) is None
    item = {"input": again.clone(), "inverse": [0.25, 0.75]}
    shared = kept_once.aside(item)
    assert shared["inverse"] == [0.25, 0.75] and shared["input"] is kept_once.KEPT.same(item["input"])
    assert kept_once.aside("left as it is") == "left as it is"


def test_a_tensor_is_held_only_while_something_uses_it():
    """Intention: when the last user lets go, the tensor is gone from the holder too."""
    kept = kept_once.KeptOnce()
    one = torch.ones(5)
    assert kept.same(one) is one and len(kept.held) == 1
    del one
    gc.collect()
    assert len(kept.held) == 0
    fresh = torch.ones(5)
    assert kept.same(fresh) is fresh


def test_a_pair_brought_back_twice_holds_each_example_once_and_answers_the_same():
    """Intention: two pairs brought back from what was kept (each from its own read, as from the book) hold their
    set-aside inputs and held-back examples as the same tensors; what they answer is unchanged."""
    pair = PopPair("kept once", ["low", "high"], VECTOR)
    rows = torch.stack([named_vector({"a": float(n), "b": 1.0}) for n in range(1, 5)])
    pair.read(rows)
    pair.hold_rows(rows[:2], ["low", "high"])
    assert len(pair.set_aside) == 4 and len(pair.normal.held_x) == 2

    def read_back() -> dict:
        """Intention: what was kept, read back as its own copy - every tensor a new one."""
        held = io.BytesIO()
        torch.save(pair.kept(), held)
        held.seek(0)
        return torch.load(held, weights_only=False)

    before = kept_once.KEPT.said()
    one = PopPair.restore(read_back(), device="cpu")
    two = PopPair.restore(read_back(), device="cpu")
    assert len(one.set_aside) == len(two.set_aside) == 4
    for a, b, was in zip(one.set_aside, two.set_aside, pair.set_aside):
        assert a["input"] is b["input"] and torch.equal(a["input"], was["input"]) and a["inverse"] == was["inverse"]
    for a, b, was in zip(one.normal.held_x, two.normal.held_x, pair.normal.held_x):
        assert a is b and torch.equal(a, was)
    for a, b in zip(one.inverse.held_t, two.inverse.held_t):
        assert a is b
    assert one.normal.held_x[0] is one.inverse.held_x[0], "a pair's two networks hold the same inputs back"
    after = kept_once.KEPT.said()
    assert after["again"] - before["again"] >= 4 + 2 + 2 + 2
    assert after["megabytes_not_held_twice"] > before["megabytes_not_held_twice"]
    assert one.read(rows, aside=False) == two.read(rows, aside=False) == pair.read(rows, aside=False)
