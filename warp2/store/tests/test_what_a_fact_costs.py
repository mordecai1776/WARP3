# WARP3/warp2/store/tests/test_what_a_fact_costs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_what_a_fact_costs.py
#  Used by   : pytest.
#  Uses      : warp2/store/store.py, warp2/store/overgraph.py.
#  Description:
#    What one fact costs on disk, measured rather than assumed, and held under
#    a stated ceiling that can only be lowered.
#  User intention (Andrew):
#    The audit's fourth rule — the per-fact cost is DESIGNED before anything is
#    stored. WARP was measured at about 1,700 bytes per tag across 399,128 of
#    them, and the size of that number is why there is a second tree at all.
# ============================================================================
from __future__ import annotations

import json

from warp2.store.overgraph import Overgraph
from warp2.store.store import Store

# The ceiling, in bytes per fact, counting the append-only lane and the
# evidence beside it. MEASURED 2026-08-28 on a real tree of 84 files and 4,824
# lane entries: 476 bytes per entry, and this is where every one of them goes.
#
#     hash + prev        148 B   31%   the chain — the price of tamper-evidence
#     subject             53 B   11%   the thing being spoken about
#     valid_from          48 B   10%   when the fact became true
#     object              44 B    9%   the thing it points at
#     key                 41 B    9%   the fact's identity, a digest
#     ts                  40 B    8%   when the entry was written
#     stamp               27 B    6%   the versions in force
#     relation            22 B    5%
#     everything else     53 B   11%
#
# A third of it is the chain and is not negotiable. The two timestamps are the
# obvious saving and are NOT taken, because `ts` is when the entry was written
# and `valid_from` is when the fact became true — they are the same number
# almost always and different exactly when it matters most.
#
# THIS NUMBER MAY ONLY EVER GO DOWN. Raising it is how 1,700 happened.
CEILING_BYTES_PER_FACT = 1200

# AND THE CEILING ALONE IS NOT ENOUGH, found 2026-08-31. Bytes-per-fact is a
# ratio, and a ratio can be improved by writing MORE cheap facts. It was: the
# tokenizer used to make a term out of any run of digits, so the fixture below
# wrote 1,228 facts where 578 were about anything — the other 650 were terms
# like `phrase:02-874231`, addresses to the microsecond a thing was opened.
# Removing them cut the lane 31% (887,510 -> 608,060 bytes for identical work)
# and RAISED bytes-per-fact from 1,103 to 1,491, because the fixed cost of the
# chain now divides among honest facts only. A guard that a 31% saving fails is
# a guard measuring the wrong thing, so the total is held too: what the same
# stated work costs, which is the number WARP's 105 GB was actually made of.
CEILING_BYTES_FOR_THE_FIXTURE = 700_000


def test_what_one_fact_costs_is_measured_and_bounded(tmp_path):
    """THE AUDIT'S FOURTH RULE, MADE MECHANICAL.

    Intention: WARP's per-tag cost was found at 105 GB, long after anything
    could be done about it. Here it is a number a test watches from the first
    day, and the ceiling can only be lowered.
    """
    store = Store(tmp_path / "state", run="cost", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    store.distiller = layer
    for index in range(60):
        subject = f"pkg/part_{index}.py"
        store.assert_fact(subject, "has", attr="user_intention",
                          value=f"hold the shrink guard at level {index}")
        store.assert_fact(subject, "defines", f"{subject}::run_{index}")
        store.assert_fact(subject, "has", attr="status", value="BUILT")
    weight = store.weight()
    assert weight["facts"] > 100
    assert weight["lane_bytes"] <= CEILING_BYTES_FOR_THE_FIXTURE, (
        f"180 stated facts cost {weight['lane_bytes']} bytes on the lane, over "
        f"the stated ceiling of {CEILING_BYTES_FOR_THE_FIXTURE} — this is the "
        f"number the audit's fourth rule is actually about")
    # Intention: the ratio is still watched, because a lane that stays small by
    # storing less than it was asked to is a different failure and this is what
    # would catch it. Read together: bytes for the work, and cost per fact.
    assert weight["bytes_per_fact_total"] <= 1600, (
        f"a fact costs {weight['bytes_per_fact_total']} bytes; the stated "
        f"ceiling for a real tree is {CEILING_BYTES_PER_FACT} and this fixture "
        f"is 60 files of nearly identical text, where the chain's fixed cost "
        f"dominates — see the note above before touching either number")


def test_where_the_bytes_go_is_answerable(tmp_path):
    """Intention: a cost nobody can break down is a cost nobody can reduce. The
    lane is one JSON object per line, so the answer is arithmetic — and the
    comment above this test is that arithmetic, run on a real tree. Since
    2026-09-24 the lane holds each fact as its tags (warp2/tags/lane.py), so
    the shares are the tags, the event, and the chain."""
    store = Store(tmp_path / "state", run="cost", view_path=tmp_path / "view.sqlite3")
    for index in range(30):
        store.assert_fact(f"a{index}.py", "depends_on", f"b{index}.py")
    lane = store.lane.path
    total = lane.stat().st_size
    lines = [line for line in lane.open(encoding="utf-8") if line.strip()]
    assert lines
    share = {}
    for raw in lines:
        entry = json.loads(raw)
        for name, value in entry.items():
            share[name] = share.get(name, 0) + len(json.dumps(value)) + len(name) + 4
    # The chain is a visible share of the cost, and knowing that is the point.
    chain = share.get("hash", 0) + share.get("prev", 0)
    assert chain / total > 0.2, "the chain should be a visible share of the cost"
    assert set(share) >= {"hash", "prev", "tags", "act", "ts"}


def test_a_fact_holds_no_field_it_does_not_need(tmp_path):
    """Intention: an absent field is not written. Most facts are a plain
    relation with no attribute, value, evidence or confidence, and writing
    `"attr": null` five times per fact is exactly the shape of boilerplate that
    put 1.7 KB on every one of WARP's 399,128 tags. In tags: a detail that is
    absent has no signature at all."""
    store = Store(tmp_path / "state", run="cost", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("a.py", "depends_on", "b.py")
    entry = json.loads(store.lane.path.read_text(encoding="utf-8").splitlines()[0])
    named = {ref for record in entry["tags"] for ref in record[1:] if isinstance(ref, str) and record[0] == "t"}
    for absent in ("attribute", "evidence", "confidence", "ended_at", "key"):
        assert absent not in named, f"{absent} was written as empty"
