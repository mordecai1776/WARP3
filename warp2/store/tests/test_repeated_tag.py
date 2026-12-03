# WARP3/warp2/store/tests/test_repeated_tag.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_repeated_tag.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : warp2/store/store.py, warp2/store/small_kg/ (BUILD_LOG 1656c),
#              warp2/tags/{facts,lane}.py.
#  Description:
#    A fact said again is the same tag (one fact, no second copy in the
#    lane), and the repeating is reduced to the knowledge that it repeated:
#    counted in the view as it happens, written to the lane as one
#    `repeated` tag per fact at the seal, read back on a rebuild.
#  User intention (Andrew, 2026-10-29): "if there is repeated data, it
#    should be the same tag over and over again. And there should be a
#    system to handle times where it is just that same repeated, like a web
#    tag ... reduce that repeating down to just a knowledge of that it did
#    repeat."
# ============================================================================
"""Tests for the repeated tag."""
from __future__ import annotations

from warp2.store.store import Store
from warp2.tags import facts
from warp2.tags.lane import body_of


def _store(tmp_path, run="r1"):
    return Store(tmp_path / "state", run=run, stamp={"code": "abc", "clauses": "gate-v1"})


def test_a_fact_said_again_is_one_fact_and_the_repeat_is_counted(tmp_path):
    store = _store(tmp_path)
    key = store.assert_fact("a", "has", attr="status", value="built")
    before = len(list(store.lane.entries()))
    for _ in range(3):
        assert store.assert_fact("a", "has", attr="status", value="built") == key
    assert len(list(store.lane.entries())) == before, "no second copy of the fact in the lane"
    assert len(store.current(subject="a", attr="status")) == 1
    said = store.repeats_of(key)
    assert said["count"] == 3 and said["first"] <= said["last"]
    assert store.repeats_of("never-such-a-key") is None


def test_the_seal_tells_the_lane_once_per_fact_and_a_rebuild_knows_it(tmp_path):
    store = _store(tmp_path)
    key = store.assert_fact("a", "has", attr="status", value="built")
    other = store.assert_fact("b", "supports", "a")
    for _ in range(4):
        store.assert_fact("a", "has", attr="status", value="built")
    store.assert_fact("b", "supports", "a")
    before = len(list(store.lane.entries()))
    assert store.flush_repeats() == 2, "one tag per repeated fact"
    assert len(list(store.lane.entries())) == before + 2
    assert store.flush_repeats() == 0, "nothing unsealed is left"
    assert store.repeats_of(key)["count"] == 4 and store.repeats_of(other)["count"] == 1
    entries = [e for e in store._facts() if e.get("fact") == "repeated"]
    assert {e["key"]: e["count"] for e in entries} == {key: 4, other: 1}
    # Intention: the view thrown away and built again from the lane knows the repeats too.
    store.rebuild()
    assert store.repeats_of(key)["count"] == 4 and store.repeats_of(other)["count"] == 1
    # Intention (BUILD_LOG 932): the same view opened again catches up from its checkpoint — the sealed entry is
    # not applied a second time.
    assert len(store.current(subject="a", attr="status")) == 1
    store.close()
    again = _store(tmp_path)
    assert again.repeats_of(key)["count"] == 4 and again.repeats_of(other)["count"] == 1


def test_the_repeated_tag_reads_back_exactly():
    row = {"subject": "a", "relation": "has", "attr": "status", "value": "built", "key": "k1"}
    records, act = facts.repeated("k1", 7, "2026-10-29T00:00:00", "2026-10-29T01:00:00", row)
    assert act[0] == facts.REPEATED
    back = facts.read(records, act)
    assert back == {"fact": "repeated", "key": "k1", "count": 7, "first": "2026-10-29T00:00:00",
                    "last": "2026-10-29T01:00:00"}
    # Intention: with no row to hand, the key alone carries it.
    records, act = facts.repeated("k2", 2, "", "", None)
    assert facts.read(records, act)["key"] == "k2"
    body = body_of({"fact": "repeated", "key": "k2", "count": 2, "first": "", "last": ""})
    assert body["act"][0] == facts.REPEATED


def test_closing_the_store_seals_the_repeats(tmp_path):
    store = _store(tmp_path)
    key = store.assert_fact("a", "has", attr="status", value="built")
    store.assert_fact("a", "has", attr="status", value="built")
    before = len(list(store.lane.entries()))
    store.close()
    again = _store(tmp_path, run="r2")
    assert len(list(again.lane.entries())) == before + 1
    assert again.repeats_of(key)["count"] == 1
