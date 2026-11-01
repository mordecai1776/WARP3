# WARP2/warp2/record/tests/test_bounds.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_bounds.py
#  Used by   : pytest.
#  Uses      : warp2/record/bounds.py, warp2/util.py.
#  Description:
#    Holds the bounds to the two things they exist for: the record stays small,
#    and RECORDING stays cheap no matter what is handed to it.
#  User intention (Andrew):
#    The second one is the measured lesson from WARP — hashing a live structure
#    on every entry cost 2242x and ate 97.8% of the running time. A test that
#    only checks the output is small would have passed the whole time that was
#    happening.
# ============================================================================
from __future__ import annotations

from warp2 import util
from warp2.record import bounds


def test_a_small_value_is_condensed_exactly_and_matches_the_one_canonical_form():
    value = {"target": "warp2/record/chain.py", "score": 900}
    got = bounds.condense(value)
    assert got["exact"] is True
    # Intention: the digest here must equal the digest anyone else computes from
    # util.canonical, or two parts of the system disagree about what a value IS.
    assert got["sha256"] == util.sha256_hex(util.canonical(value).encode("utf-8"))
    assert got["bytes"] == len(util.canonical(value).encode("utf-8"))


def test_an_oversized_value_is_marked_as_a_prefix_rather_than_claimed_whole():
    bloat = "x" * (bounds.MAX_HASH_BYTES + 1024)
    got = bounds.condense(bloat)
    assert got["exact"] is False
    assert got["bytes"] == bounds.MAX_HASH_BYTES
    # A prefix digest presented as the value's digest would be a quiet lie; the
    # flag is what stops a reader trusting it.
    assert len(got["preview"]) <= bounds.PREVIEW_CHARS


def test_the_cost_of_recording_follows_the_cap_and_not_the_value(monkeypatch):
    """THE 2242x LESSON, AS A TEST.

    A live structure gets passed into an action's arguments. If condensing walks
    all of it, the price of recording is set by whatever the caller happened to
    hold. This counts how much of the structure was actually touched.
    """
    touched = {"count": 0}

    class Counted:
        def __repr__(self) -> str:
            touched["count"] += 1
            return '"' + "y" * 64 + '"'

    monkeypatch.setattr(bounds, "MAX_HASH_BYTES", 1024)
    huge = [Counted() for _ in range(20000)]
    got = bounds.condense(huge)

    assert got["exact"] is False
    # 1024 bytes of cap over ~66 bytes per item: a couple of dozen items, not
    # twenty thousand. The generous ceiling is deliberate — the law is "bounded
    # by the cap", not an exact count that would break on a formatting change.
    assert touched["count"] < 100, f"walked {touched['count']} items for a 1 KB cap"


def test_a_payload_is_told_apart_from_a_fact_about_what_happened():
    assert bounds.is_payload("x" * (bounds.MAX_VALUE_BYTES + 1)) is True
    assert bounds.is_payload({"path": "warp2/util.py", "lines": 61}) is False


def test_bytes_and_text_condense_to_the_same_shape():
    for value in (b"raw bytes here", "raw bytes here"):
        got = bounds.condense(value)
        assert set(got) == {"sha256", "bytes", "exact", "preview"}
        assert got["exact"] is True


def test_every_cap_can_be_set_by_the_user(monkeypatch):
    # Intention: Adaptive — a limit with no user setting behind it is the magic
    # number the file template forbids.
    monkeypatch.setenv("WARP2_RECORD_MAX_VALUE_BYTES", "999")
    assert bounds._cap("WARP2_RECORD_MAX_VALUE_BYTES", 4096) == 999
    monkeypatch.setenv("WARP2_RECORD_MAX_VALUE_BYTES", "not a number")
    assert bounds._cap("WARP2_RECORD_MAX_VALUE_BYTES", 4096) == 4096
    monkeypatch.setenv("WARP2_RECORD_MAX_VALUE_BYTES", "4")
    assert bounds._cap("WARP2_RECORD_MAX_VALUE_BYTES", 4096) == 256
