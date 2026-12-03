# WARP3/projects/behemoth_eye/eye/tests/test_name_projection.py
# Pathway   : WARP3 / Eye / shared name projection.
# Used by   : pytest.
# Uses      : eye/space.py, pairs/fronts.py, torch, pytest, hashlib.
# Description: exact output and fallback behavior of the CPU projection.
# User intention: fit the worker's full tag input without changing observations or learned wiring.
"""CPU batching retains the existing scalar name projection, including fallback cases."""
import hashlib

import pytest
import torch

from behemoth_eye.eye import space
from behemoth_eye.pairs.fronts import named_vector


def _collision_values():
    found = []
    i = 0
    while len(found) < 6:
        name = f"collision-{i}"
        digest = hashlib.blake2b(name.encode(), digest_size=8).digest()
        if int.from_bytes(digest[:4], "little") % space.SPACE_WIDTH == 9:
            found.append((name, 1.0 if digest[4] & 1 else -1.0))
        i += 1
    return {name: value * sign for (name, sign), value in
            zip(found, [1e20, 1.0, -1e20, -0.0, 0.25, -0.25])}


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
@pytest.mark.parametrize("kind", ["empty", "names", "collisions", "nonfinite", "overflow"])
def test_projection_matches_scalar_bytes_or_exception(dtype, kind):
    old = torch.get_default_dtype()
    torch.set_default_dtype(dtype)
    try:
        features = {"empty": {}, "names": {1: 0.2, "1": -0.3, "猫": 0.0, "negative": -3.25},
                    "collisions": _collision_values(),
                    "nonfinite": {"nan": float("nan"), "inf": float("inf"), "minus": -float("inf")},
                    "overflow": {"large": 1e100}}[kind]
        clean = {str(k): float(v) for k, v in features.items()}
        try:
            expected = named_vector(clean, space.SPACE_WIDTH)
        except Exception as exc:
            with pytest.raises(type(exc)) as caught:
                space.names_vector(features)
            assert str(caught.value) == str(exc)
        else:
            actual = space.names_vector(features)
            assert actual.dtype == expected.dtype and actual.device == expected.device
            assert torch.equal(actual.view(torch.uint8), expected.view(torch.uint8))
    finally:
        torch.set_default_dtype(old)


@pytest.mark.parametrize("dtype", [torch.float16, torch.bfloat16])
def test_other_cpu_dtypes_keep_reference_dispatch(dtype, monkeypatch):
    old = torch.get_default_dtype()
    calls = []
    def reference(*a, **kw):
        calls.append(True)
        return named_vector(*a, **kw)
    monkeypatch.setattr(space, "named_vector", reference)
    torch.set_default_dtype(dtype)
    try:
        actual = space.names_vector({"a": 0.1})
        assert calls == [True]
        assert torch.equal(actual, named_vector({"a": 0.1}, space.SPACE_WIDTH))
    finally:
        torch.set_default_dtype(old)


def test_non_cpu_device_keeps_reference_dispatch(monkeypatch):
    calls = []
    def reference(*a, **kw):
        calls.append(kw["device"])
        return named_vector(*a, **kw)
    monkeypatch.setattr(space, "named_vector", reference)
    actual = space.names_vector({"a": 1.0}, device="meta")
    assert calls == ["meta"] and actual.device.type == "meta"


def test_cache_does_not_keep_values_or_grow_without_bound():
    first = space.names_vector({"mutable": 1.0})
    second = space.names_vector({"mutable": -2.0})
    assert torch.equal(second, -2 * first)
    first.zero_()
    assert torch.equal(second, named_vector({"mutable": -2.0}, space.SPACE_WIDTH))
    space.names_vector({f"unique-{i}": 1.0 for i in range(5000)})
    assert space._name_place.cache_info().currsize <= 4096
