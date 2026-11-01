# WARP2/warp2/ui/web_counts.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/web_counts.py
#  Used by   : warp2/ui/snapshot.py (ObserverSnapshot._read_kg).
#  Uses      : warp2/store/web_membership.py (which web a fact is in),
#              warp2/store/store.py (the fact view, read only);
#              warp2/ui/theme.py (titles, icons, descriptions);
#              (stdlib) datetime.
#  Description:
#    What each overarching web actually holds, counted from the facts that
#    are in it — and how much of it arrived in the last day, from when each
#    fact was recorded.
#      * OF_WEB — which web each relation belongs to. A relation belongs to
#        exactly ONE web, so the counts add up to the whole and a share is a
#        share of something real.
#      * read(store) — a row per web: how many live facts it holds, its
#        share of all live facts, how many were recorded in the last day,
#        what that is as a rate against what it held before that day, and
#        the anchors it really has (none means none).
#    Nothing here is invented. A web with no facts reads zero, and a rate
#    that cannot be worked out reads None, which the cockpit shows as "not
#    measured" rather than as a number.
#  User intention (Andrew, 2026-09-20): "we need to make sure all of it is
#    real and correct" — after the cockpit was found showing fixed growth
#    percentages, counts made from multipliers, a floor that replaced an
#    empty web with total facts over 35, and invented anchor names.
# ============================================================================
"""What each web really holds, and what arrived in the last day."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from warp2.store import web_membership as membership

# Intention: WHICH WEB A FACT IS IN IS ONE ANSWER, GIVEN IN ONE PLACE —
# warp2/store/web_membership.py. This file used to keep its own map of
# relation names to webs, and most of those names (`trains`, `practices`,
# `strain` ...) are not in the store's vocabulary at all, so four webs could
# never hold anything (2026-09-20).
OF_WEB = membership.FED_BY   # kept name: what feeds each web, read by the cockpit
WEBS: tuple = membership.WEBS

DAY = timedelta(days=1)


def _since(when: datetime) -> str:
    """Intention: the store keeps times as ISO text, so a bound is text too."""
    return when.astimezone(timezone.utc).isoformat()


def read(store, anchors: dict | None = None) -> dict:
    """A row per web, counted from the facts in it.

    Intention: three readings and nothing else — what it holds now, what
    arrived in the last day, and what that is as a rate. `anchors` is the
    real anchors already read for each web; a web with none is given none.
    Which facts are in which web is warp2/store/web_membership.py's answer,
    the same one the keeper and the joiner use.
    """
    day_ago = _since(datetime.now(timezone.utc) - DAY)
    now, today, _total_new = membership.counts_and_today(store, day_ago)
    total = sum(now.values())
    out = {}
    for name in membership.WEBS:
        held, new = now.get(name, 0), today.get(name, 0)
        before = held - new
        # Intention: a rate needs something to have been there before it. No
        # facts before the day means there is no rate to state, and None is
        # what the cockpit shows as "not measured".
        rate = (new / before) if before > 0 else None
        out[name] = {
            "name": name,
            "fact_count": held,
            "share_pct": round(held * 100.0 / total, 1) if total else 0.0,
            "new_today": new,
            "growth_rate": None if rate is None else round(rate * 100.0, 1),
            "fed_by": membership.FED_BY.get(name, ""),
            "relations": [],
            "anchors": list((anchors or {}).get(name, []))[:3],
        }
    return out


def velocity(store, rows: dict | None = None) -> int:
    """Intention: how many live facts were recorded in the last day — counted, not a fraction of the total."""
    if rows is not None:
        return sum(int(row.get("new_today") or 0) for row in rows.values())
    day_ago = _since(datetime.now(timezone.utc) - DAY)
    rows = store.view.query(
        "SELECT count(*) as count FROM fact WHERE valid_to IS NULL AND recorded_at >= ?", (day_ago,))
    return int(rows[0].get("count", 0)) if rows else 0
