# WARP3/warp2/record/tests/test_evidence.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_evidence.py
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
    # BUILD_LOG 2381: a payload is kept in the warp's own dehydrated form; both ways it can be wrong are refused.
    from warp2.record.evidence_small import kept

    store = Evidence(tmp_path)
    digest = store.put("the original")
    path = store._path(digest)
    path.write_bytes(kept(digest, b"something else"))           # a sound dehydrated file of other content
    with pytest.raises(EvidenceCorruption):
        store.get(digest)
    path.write_bytes(b"not a dehydrated file at all")           # bytes that are no dehydrated form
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


def test_a_new_payload_goes_in_dehydrated_and_never_as_zlib(tmp_path):
    """BUILD_LOG 2381 (Andrew 2026-11-28 14:43: "nothing should be able to go into it unless it is dehydrated")."""
    from warp2.record.evidence_small import is_small

    store = Evidence(tmp_path)
    digests = [store.put("a line of text\n" * 400), store.put(b"\x00\xff bytes that are not text" * 50),
               store.put({"a": [1, 2, 3], "b": "c"})]
    files = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert len(files) == 3 and all(path.suffix == ".part" and is_small(path.read_bytes()) for path in files)
    assert store.get(digests[0]) == b"a line of text\n" * 400
    assert store.get(digests[1]) == b"\x00\xff bytes that are not text" * 50
    assert store.weight()["dehydrated_items"] == 3


def test_a_payload_kept_before_as_zlib_is_still_read_and_not_written_twice(tmp_path):
    import zlib
    from warp2.util import sha256_hex

    store = Evidence(tmp_path)
    raw = b"kept the old way" * 30
    digest = sha256_hex(raw)
    old = store._old_path(digest)
    old.parent.mkdir(parents=True)
    old.write_bytes(zlib.compress(raw))
    assert store.has(digest) and store.get(digest) == raw
    assert store.put(raw) == digest and not store._path(digest).exists()       # already here: not put in again
    assert store.weight() == {"items": 1, "stored_bytes": old.stat().st_size, "dehydrated_items": 0}


def test_a_payload_whose_dehydrated_form_does_not_read_back_is_refused_and_nothing_is_written(tmp_path, monkeypatch):
    from warp2.record import evidence_small

    monkeypatch.setattr(evidence_small, "back", lambda small: b"not what went in")
    store = Evidence(tmp_path)
    with pytest.raises(evidence_small.NotDehydrated):
        store.put("a payload")
    assert not [path for path in tmp_path.rglob("*") if path.is_file()]


def test_a_payload_whose_own_file_is_gone_is_read_from_the_corpus_behind_the_folder(tmp_path):
    """BUILD_LOG 2387: the reading half that must be in place before any payload's own file is taken out."""
    import zlib
    from warp2.corpus.convert.state_text import keep_state_text
    from warp2.util import sha256_hex

    state = tmp_path / "state"
    store = Evidence(state / "evidence")
    import random
    rng = random.Random(7)
    shared = " ".join("w%04d" % rng.randrange(3000) for _ in range(4000))     # what the payloads have in common
    payloads = [("payload %d\n%s\n" % (n, shared)).encode("utf-8") for n in range(8)]
    digests = [sha256_hex(raw) for raw in payloads]
    for raw, digest in zip(payloads, digests):
        old = store._old_path(digest)
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_bytes(zlib.compress(raw, 6))
    keep_state_text(state, say=lambda *_a, **_k: None)                         # the dehydrate step keeps them in parts
    for digest in digests[:2]:
        store._old_path(digest).unlink()                                       # their own files are gone
    fresh = Evidence(state / "evidence")
    assert all(fresh.has(digest) for digest in digests)
    assert [fresh.get(digest) for digest in digests] == payloads               # from the corpus, and from the files
    assert fresh.put(payloads[2]) == digests[2] and not fresh._path(digests[2]).exists()   # its file is here: not again
    with pytest.raises(KeyError):
        fresh.get("0" * 64)                                                    # held nowhere: still a key error
    assert not Evidence(tmp_path / "no_state_above").has("0" * 64)            # no corpus above the folder: no error

