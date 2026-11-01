# WARP2/warp2/ui/tests/test_web_counts.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/tests/test_web_counts.py
#  Used by   : pytest.
#  Uses      : warp2/ui/web_counts.py (OF_WEB, WEBS, read, velocity).
#  Description:
#    #123 — what each overarching web holds is counted, not invented: every
#    relation belongs to exactly one web, an empty web reads zero instead of
#    a floor, the shares add up to a hundred, and a web with nothing before
#    the day has no growth rate rather than a made-up one.
#  User intention (Andrew, 2026-09-20): "we need to make sure all of it is
#    real and correct".
# ============================================================================
from __future__ import annotations

from warp2.ui import web_counts


class _View:
    """Intention: the store's fact view, answering the counts the reading asks for.

    Intention (#124): the counts come back by WEB now, because which web a
    fact is in is warp2/store/web_membership.py's answer, asked in SQL.
    """

    def __init__(self, live: dict, fresh: dict) -> None:
        self.live, self.fresh = live, fresh

    def query(self, sql: str, args: tuple = ()):  # noqa: D401
        if "GROUP BY" not in sql:
            return [{"count": sum(self.fresh.values())}]
        return [{"web": w, "total_count": c,
                 "today_count": self.fresh.get(w, 0)}
                for w, c in self.live.items()]


class _Store:
    def __init__(self, view) -> None:
        self.view = view


def test_every_web_names_the_system_that_fills_it():
    """Intention: a starved web must be able to say whose job it was (#124)."""
    assert set(web_counts.OF_WEB) == set(web_counts.WEBS)
    assert all(web_counts.OF_WEB[name] for name in web_counts.WEBS)


def test_the_counts_are_the_facts_and_the_shares_add_up():
    """Intention: no multipliers, no floor — what is in the web is what it says."""
    store = _Store(_View({"semantic": 60, "provenance": 40}, {"semantic": 10}))
    rows = web_counts.read(store)
    assert rows["semantic"]["fact_count"] == 60
    assert rows["provenance"]["fact_count"] == 40
    assert round(sum(r["share_pct"] for r in rows.values())) == 100
    # Intention: an empty web reads empty. It used to be given total / 35.
    assert rows["karma"]["fact_count"] == 0 and rows["lens"]["fact_count"] == 0
    assert rows["karma"]["anchors"] == []


def test_growth_is_what_came_in_the_last_day_and_is_none_when_there_is_nothing_to_compare():
    """Intention: a rate is measured against what was there before, or not stated."""
    store = _Store(_View({"semantic": 60, "karma": 5}, {"semantic": 10, "karma": 5}))
    rows = web_counts.read(store)
    assert rows["semantic"]["new_today"] == 10
    assert rows["semantic"]["growth_rate"] == 20.0     # 10 new on 50 that were there
    assert rows["karma"]["growth_rate"] is None        # all 5 arrived today
    assert web_counts.velocity(store) == 15


def test_a_fact_nobody_has_placed_is_counted_as_unplaced():
    """Intention: a fact no rule places shows up as 'other' instead of disappearing."""
    store = _Store(_View({"other": 7}, {}))
    rows = web_counts.read(store)
    assert rows["other"]["fact_count"] == 7
