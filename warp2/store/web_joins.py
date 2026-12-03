# WARP3/warp2/store/web_joins.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/web_joins.py
#  Used by   : warp2/work/side/webs.py (the keep_webs step),
#              warp2/store/tests/test_web_joins.py.
#  Uses      : warp2/store/small_kg/webs.py (which web a fact is in, on the KG's
#              own codes - BUILD_LOG 1656c).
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


# Intention: how many new subjects one pass looks at. The rest are still
# there next pass; a pass that scanned everything would grow with the store.
MOST_SUBJECTS = 400
# Intention: how many (thing, web) groups the crossing pass and the known names take - the size the old grouped
# question was bounded to; the rest wait for the next pass.
CROSSING_GROUPS = 20000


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
        already written about in both ways of looking. (BUILD_LOG 1656c: the
        webs worked out on the small KG's codes, in the order of the things'
        names, the first CROSSING_GROUPS of them as the old grouped question took.)
        """
        webs: dict = {}
        for subject, web in self._subject_webs((), since)[:CROSSING_GROUPS]:
            webs.setdefault(subject, set()).add(web)
        return [{"subject": s, "webs": sorted(w)} for s, w in webs.items() if len(w) > 1]

    def _subject_webs(self, prefixes: tuple, since: str) -> list:
        """Intention: every distinct (thing, web) of the live facts - of things beginning with one of `prefixes`
        when given, written since `since` when given - from the small KG and its edge, by the same rules."""
        from warp2.store.small_kg import webs
        kg = self.store.kg
        with kg._lock:
            kg.catch_up()
            found = set(webs.subject_webs(kg, prefixes, webs.since_code(since)) if kg.rows is not None else [])
            for row in kg.edge.rows.values():
                subject = str(row.get("subject") or "")
                if row.get("valid_to") is not None or row.get("reason") is not None:
                    continue
                if prefixes and not subject.startswith(tuple(prefixes)):
                    continue
                if since and str(row.get("recorded_at") or "") < since:
                    continue
                found.add((subject, webs.row_web(subject, row.get("relation"), row.get("attr"))))
        return sorted(found)

    def near_names(self, since: str = "") -> list:
        """Subjects in one web whose name is a name in another web.

        Intention: a name is evidence, not proof. What is written down is
        that the names meet, and which web the other one is in.
        """
        fresh = self._subject_webs((), since)[:MOST_SUBJECTS]
        if not fresh:
            return []
        known = self._subject_webs(("concept:", "skill:", "recipe:", "problem:", "area:", "proof:"), "")
        by_name: dict = {}
        for subject, web in known[:CROSSING_GROUPS]:
            by_name.setdefault(_tidy(subject), []).append((subject, web))
        met = []
        for subject, web in fresh:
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
