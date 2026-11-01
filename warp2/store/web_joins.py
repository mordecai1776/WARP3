# WARP2/warp2/store/web_joins.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/web_joins.py
#  Used by   : warp2/work/side/webs.py (the keep_webs step),
#              warp2/store/tests/test_web_joins.py.
#  Uses      : warp2/store/web_membership.py (which web a fact is in).
#  Description:
#    What tries to connect the webs. Two things, both measured:
#      * crossings — a subject whose facts fall in more than one web is a
#        thing two ways of looking already share. The webs it is in are
#        written on it (`in_webs`), so a crossing can be found again without
#        this scan.
#      * near names — a subject in one web whose name is exactly the name of
#        a subject in another is written down as such (`same_name_in:<web>`).
#        That is a fact about names, not a claim that they are the same
#        thing; it is what a later step (or a person) confirms or refuses.
#    Only what arrived since the last look is scanned, so the cost follows
#    the new work rather than the size of the store.
#  User intention (Andrew, 2026-09-20): "along with something that tries to
#    connect them."
# ============================================================================
"""What crosses between the webs."""
from __future__ import annotations

from warp2.store import web_membership as membership

# Intention: how many new subjects one pass looks at. The rest are still
# there next pass; a pass that scanned everything would grow with the store.
MOST_SUBJECTS = 400


def _tidy(subject: str) -> str:
    """Intention: the name inside a subject key, so 'skill:fast hash' and 'concept:fast_hash' meet."""
    text = str(subject)
    if ":" in text and not text.startswith("http"):
        text = text.split(":", 1)[1]
    return " ".join(text.replace("_", " ").replace("-", " ").lower().split())


class WebJoins:
    """Finds what the webs already share, and what may be the same thing."""

    def __init__(self, store) -> None:
        """Intention: reads the fact view, writes on the subjects it joins."""
        self.store = store

    def crossings(self, since: str = "") -> list:
        """Subjects whose facts are in more than one web.

        Intention: the crossing is not made, it is found — the subject was
        already written about in both ways of looking.
        """
        where = "valid_to IS NULL" + (" AND recorded_at >= ?" if since else "")
        args = (since,) if since else ()
        rows = self.store.view.query(
            f"SELECT subject, {membership.case()} FROM fact WHERE {where} "
            "GROUP BY subject, web LIMIT 20000", args)
        webs: dict = {}
        for row in rows:
            webs.setdefault(str(row.get("subject") or ""), set()).add(str(row.get("web") or "other"))
        return [{"subject": s, "webs": sorted(w)} for s, w in webs.items() if len(w) > 1]

    def near_names(self, since: str = "") -> list:
        """Subjects in one web whose name is a name in another web.

        Intention: a name is evidence, not proof. What is written down is
        that the names meet, and which web the other one is in.
        """
        where = "valid_to IS NULL" + (" AND recorded_at >= ?" if since else "")
        args = (since,) if since else ()
        fresh = self.store.view.query(
            f"SELECT DISTINCT subject, {membership.case()} FROM fact WHERE {where} "
            f"LIMIT {MOST_SUBJECTS}", args)
        if not fresh:
            return []
        known = self.store.view.query(
            f"SELECT DISTINCT subject, {membership.case()} FROM fact WHERE valid_to IS NULL "
            "AND (subject LIKE 'concept:%' OR subject LIKE 'skill:%' OR subject LIKE 'recipe:%' "
            "OR subject LIKE 'problem:%' OR subject LIKE 'area:%' OR subject LIKE 'proof:%') "
            "LIMIT 20000")
        by_name: dict = {}
        for row in known:
            by_name.setdefault(_tidy(row.get("subject")), []).append(
                (str(row.get("subject")), str(row.get("web"))))
        met = []
        for row in fresh:
            subject, web = str(row.get("subject") or ""), str(row.get("web") or "")
            name = _tidy(subject)
            if not name:
                continue
            for other, other_web in by_name.get(name, []):
                if other != subject and other_web != web:
                    met.append({"subject": subject, "web": web,
                                "other": other, "other_web": other_web})
        return met

    def join(self, since: str = "") -> dict:
        """One pass: write down what crosses, and what may be the same thing."""
        crossed = self.crossings(since)
        for row in crossed:
            self.store.assert_fact(row["subject"], "has", attr="in_webs",
                                   value=",".join(row["webs"]))
        met = self.near_names(since)
        for row in met:
            self.store.assert_fact(row["subject"], "has",
                                   attr=f"same_name_in:{row['other_web']}", value=row["other"])
        pairs: dict = {}
        for row in crossed:
            webs = row["webs"]
            for one in range(len(webs)):
                for two in range(one + 1, len(webs)):
                    pairs[f"{webs[one]}+{webs[two]}"] = pairs.get(f"{webs[one]}+{webs[two]}", 0) + 1
        return {"crossings": len(crossed), "pairs": pairs, "same_name": len(met)}
