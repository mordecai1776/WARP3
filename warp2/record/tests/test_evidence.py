# WARP2/warp2/record/tests/test_evidence.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_evidence.py
#  Used by   : pytest.
#  Uses      : warp2/record/evidence.py.
#  Description:
#    Holds the payload lane to exactness, dedupe, and refusing to hand back
#    something that is no longer what it claims to be.
#  User intention (Andrew):
#    Dehydrate, never delete — and byte-identical on the way back, or the
#    preservation is worthless.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.record.evidence import Evidence, EvidenceCorruption


def test_content_comes_back_byte_identical(tmp_path):
    store = Evidence(tmp_path)
    original = ("def build():\n    return 1\n" * 500).encode("utf-8")
    digest = store.put(original)
    assert store.get(digest) == original


def test_the_same_content_stored_twice_costs_once(tmp_path):
    store = Evidence(tmp_path)
    first = store.put("the same body")
    second = store.put("the same body")
    assert first == second
    assert store.weight()["items"] == 1


def test_it_actually_compresses_what_it_stores(tmp_path):
    store = Evidence(tmp_path)
    body = "repeated line\n" * 5000
    store.put(body)
    # Intention: a number, not a hope. If this ever stops holding, preservation
    # has quietly become a copy.
    assert store.weight()["stored_bytes"] < len(body.encode("utf-8")) / 4


def test_a_structure_round_trips_through_its_one_canonical_form(tmp_path):
    store = Evidence(tmp_path)
    digest = store.put({"b": [1, 2], "a": "x"})
    assert store.text(digest) == '{"a":"x","b":[1,2]}'


def test_corrupted_bytes_are_refused_rather_than_returned(tmp_path):
    import zlib

    store = Evidence(tmp_path)
    digest = store.put("the original")
    path = store._path(digest)
    path.write_bytes(zlib.compress(b"something else"))
    with pytest.raises(EvidenceCorruption):
        store.get(digest)


def test_a_missing_digest_is_a_key_error_not_an_empty_answer(tmp_path):
    store = Evidence(tmp_path)
    with pytest.raises(KeyError):
        store.get("0" * 64)


def test_a_reference_is_readable_without_fetching_the_payload(tmp_path):
    store = Evidence(tmp_path)
    ref = store.reference("first line of the answer\n" + "x" * 10000)
    assert ref["bytes"] > 10000
    assert ref["preview"].startswith("first line of the answer")
    assert store.get(ref["evidence"]).startswith(b"first line")


def test_storage_fans_out_instead_of_one_flat_directory(tmp_path):
    # Intention: WARP's lock directory reached 37,983 files in one folder and
    # every acquisition paid for it. The fan-out is the fix, and it is here so
    # nobody flattens it later.
    store = Evidence(tmp_path)
    digest = store.put("anything")
    assert store._path(digest).parent.name == digest[:2]


def test_what_comes_out_is_exactly_what_went_in_or_it_does_not_go_in(tmp_path):
    """THE EXACTNESS GATE, ON THE WAY IN.

    Intention: this store's whole promise is that what comes out is what went
    in. JSON coerces silently — a tuple comes back a list, a non-string key
    comes back a string — and a store that preserves an ALMOST copy while
    promising an exact one is worse than one that refuses. So the divergence is
    NAMED, by path, and the caller is told what to change.
    """
    import pytest

    from warp2.util import exactness_gap
    store = Evidence(tmp_path / "evidence")

    exact = {"a": [1, 2, 3], "b": {"c": "x"}, "d": None, "e": 1.5, "f": True}
    digest = store.put(exact)
    import json
    assert json.loads(store.text(digest)) == exact

    with pytest.raises(ValueError) as refused:
        store.put({"a": (1, 2)})
    assert "$.a (a tuple becomes a list)" in str(refused.value)
    assert "JSON-native" in str(refused.value)

    with pytest.raises(ValueError) as refused:
        store.put({1: "x"})
    assert "non-string key" in str(refused.value)

    # NaN is exact: the value survives the round trip perfectly, and it is only
    # the comparison that lies about it.
    assert exactness_gap(float("nan"), float("nan")) == ""
    assert exactness_gap(1, 1.0).startswith("$ (int becomes float)")
    assert exactness_gap(True, 1) == "$"
