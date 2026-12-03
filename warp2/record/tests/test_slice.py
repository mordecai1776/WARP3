# WARP3/warp2/record/tests/test_slice.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_slice.py
#  Used by   : pytest.
#  Uses      : warp2/record/slice.py.
#  Description:
#    Holds backward slicing to finding the cause rather than the symptom, and
#    to leaving out what is true but irrelevant.
#  User intention (Andrew, 2026-08-27):
#    From the trace research: the node where an error MANIFESTS is usually not
#    the node where it ORIGINATES. These tests are that distinction.
# ============================================================================
from __future__ import annotations

from warp2.record import slice as slice_mod


def _entry(seq, verb, consumed=(), produced=(), outcome="ok"):
    return {"seq": seq, "verb": verb, "consumed": list(consumed),
            "produced": list(produced), "outcome": outcome}


def test_the_cause_is_found_upstream_of_where_the_error_showed():
    entries = [
        _entry(0, "research", produced=["notes.md"]),
        _entry(1, "plan", consumed=["notes.md"], produced=["plan.md"]),
        _entry(2, "build", consumed=["plan.md"], produced=["part.py"]),
        _entry(3, "test", consumed=["part.py"], outcome="error"),
    ]
    chain = [e["verb"] for e in slice_mod.why(entries)]
    assert chain == ["research", "plan", "build", "test"]


def test_work_that_could_not_have_caused_it_is_left_out():
    entries = [
        _entry(0, "unrelated_a", produced=["a.md"]),
        _entry(1, "research", produced=["notes.md"]),
        _entry(2, "unrelated_b", consumed=["a.md"], produced=["b.md"]),
        _entry(3, "build", consumed=["notes.md"], outcome="error"),
    ]
    chain = [e["verb"] for e in slice_mod.why(entries)]
    assert chain == ["research", "build"]


def test_the_last_producer_before_the_failure_is_the_one_blamed():
    # Intention: an artifact written twice has two histories. Attributing a
    # failure to the wrong one is worse than attributing it to nothing.
    entries = [
        _entry(0, "first_write", produced=["shared.py"]),
        _entry(1, "second_write", produced=["shared.py"]),
        _entry(2, "use", consumed=["shared.py"], outcome="error"),
    ]
    chain = [e["verb"] for e in slice_mod.why(entries)]
    assert chain == ["second_write", "use"]


def test_a_cancellation_counts_as_a_failure_worth_tracing():
    entries = [
        _entry(0, "plan", produced=["plan.md"]),
        _entry(1, "build", consumed=["plan.md"], outcome="cancelled"),
    ]
    assert [e["verb"] for e in slice_mod.why(entries)] == ["plan", "build"]


def test_a_lane_with_no_failure_yields_nothing_rather_than_everything():
    entries = [_entry(0, "a", produced=["x"]), _entry(1, "b", consumed=["x"])]
    assert slice_mod.why(entries) == []


def test_the_slice_can_be_limited_to_the_nearest_causes():
    entries = [
        _entry(0, "far", produced=["a"]),
        _entry(1, "near", consumed=["a"], produced=["b"]),
        _entry(2, "fail", consumed=["b"], outcome="error"),
    ]
    near = [e["verb"] for e in slice_mod.backward(entries, 2, depth=2)]
    assert near == ["near", "fail"]


def test_the_life_of_one_artifact_can_be_read_in_order():
    entries = [
        _entry(0, "write", produced=["graph.json"]),
        _entry(1, "elsewhere", produced=["other"]),
        _entry(2, "read", consumed=["graph.json"]),
    ]
    assert [e["verb"] for e in slice_mod.history(entries, "graph.json")] == ["write", "read"]
