# WARP3/warp2/ui/tests/test_web_counts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/tests/test_web_counts.py
#  Used by   : pytest.
#  Uses      : warp2/ui/web_counts.py (OF_WEB, WEBS, read, velocity),
#              warp2/store/store.py (a real store: the counts are asked of the
#              KG, BUILD_LOG 1656c).
#  Description:
#    #123 — what each overarching web holds is counted, not invented: every
#    relation belongs to exactly one web, an empty web reads zero instead of
#    a floor, the shares add up to a hundred, and a web with nothing before
#    the day has no growth rate rather than a made-up one.
#  User intention (Andrew, 2026-09-20): "we need to make sure all of it is
#    real and correct".
# ============================================================================
from __future__ import annotations

import time
from datetime import datetime, timezone

from warp2.store.store import Store
from warp2.ui import web_counts


def _semantic(store, many: int, first: int = 0) -> None:
    """Intention: facts no other web's rule takes - the semantic web's."""
    for n in range(first, first + many):
        store.assert_fact(f"thing:{n}", "has", attr="name", value=f"thing number {n}")


def _the_day_began_now(monkeypatch) -> None:
    """Intention: "the last day" begins at this moment, so what is written next arrived today and what was written
    before did not."""
    time.sleep(0.05)
    began = datetime.now(timezone.utc)
    time.sleep(0.05)
    monkeypatch.setattr(web_counts, "DAY", datetime.now(timezone.utc) - began)


def test_every_web_names_the_system_that_fills_it():
    """Intention: a starved web must be able to say whose job it was (#124)."""
    assert set(web_counts.OF_WEB) == set(web_counts.WEBS)
    assert all(web_counts.OF_WEB[name] for name in web_counts.WEBS)


def test_the_counts_are_the_facts_and_the_shares_add_up(tmp_path):
    """Intention: no multipliers, no floor — what is in the web is what it says."""
    store = Store(tmp_path / "state", run="web counts")
    try:
        _semantic(store, 6)
        for n in range(4):
            store.assert_fact(f"thing:{n}", "derives", f"thing:{n + 1}")
        rows = web_counts.read(store)
        assert rows["semantic"]["fact_count"] == 6
        assert rows["provenance"]["fact_count"] == 4
        assert round(sum(r["share_pct"] for r in rows.values())) == 100
        # Intention: an empty web reads empty. It used to be given total / 35.
        assert rows["karma"]["fact_count"] == 0 and rows["lens"]["fact_count"] == 0
        assert rows["karma"]["anchors"] == []
    finally:
        store.close()


def test_growth_is_what_came_in_the_last_day_and_is_none_when_there_is_nothing_to_compare(tmp_path, monkeypatch):
    """Intention: a rate is measured against what was there before, or not stated."""
    store = Store(tmp_path / "state", run="web counts")
    try:
        _semantic(store, 5)
        _the_day_began_now(monkeypatch)
        _semantic(store, 1, first=5)
        for n in range(2):
            store.assert_fact(f"thing:{n}", "has", attr="refusals", value=str(n + 1))
        rows = web_counts.read(store)
        assert rows["semantic"]["new_today"] == 1
        assert rows["semantic"]["growth_rate"] == 20.0     # 1 new on 5 that were there
        assert rows["karma"]["growth_rate"] is None        # both arrived today
        assert web_counts.velocity(store) == 3
    finally:
        store.close()


def test_every_standing_fact_is_counted_in_one_web(tmp_path):
    """Intention: a fact shows up in one web instead of disappearing - the counts add up to the facts that stand,
    and a fact that stopped being true is in none."""
    store = Store(tmp_path / "state", run="web counts")
    try:
        _semantic(store, 3)
        store.assert_fact("area:kg", "contains", "thing:0")
        store.assert_fact("incident:1", "has", attr="name", value="a fall")
        ended = store.assert_fact("thing:9", "has", attr="name", value="gone soon")
        store.invalidate(ended, "it was wrong")
        rows = web_counts.read(store)
        assert sum(r["fact_count"] for r in rows.values()) == 5
        assert rows["structural"]["fact_count"] == 1 and rows["problem"]["fact_count"] == 1
    finally:
        store.close()
