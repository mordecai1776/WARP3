# WARP3/warp2/store/web_membership.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/web_membership.py
#  Used by   : warp2/ui/web_counts.py (what the cockpit counts),
#              warp2/store/web_keeper.py, warp2/store/web_joins.py,
#              warp2/webs/eat_old.py (each thing's count of live facts in
#              each old web, and the same-name meetings - BUILD_LOG 1638c),
#              warp2/store/tests/test_web_membership.py.
#  Uses      : warp2/store/small_kg/webs.py (the rules on the KG's codes), the
#              store's questions (read only).
#  Description:
#    Which web a fact belongs to. ONE fact is in ONE web, decided by what the
#    fact is about — the kind of subject, then the attribute it carries, then
#    its relation. The store's vocabulary stays the ten relations it has
#    always had (warp2/store/schema.py); a web is a question asked of what is
#    already written, not a second vocabulary to keep in step.
#      * WEBS — the webs, in the order the rules are tried.
#      * RULES — a rule per web: (web, SQL test). First match wins.
#      * CASE — the whole thing as one SQL expression, so a count is one
#        query over the view rather than a pass in Python.
#      * FED_BY — which system fills each web, by name, so a web that is
#        starved can say whose job it was.
#      * live_by_web / same_name_meetings — the two questions the connection
#        web asks of the old webs, asked here with the rules, so nothing in
#        warp2/webs reads the store's view itself (BUILD_LOG 1638c).
#  User intention (Andrew, 2026-09-20): "We need to make sure there are
#    systems to fill out each web that run each run." The webs read empty
#    because they were being counted by relation names the store does not
#    have (`trains`, `practices`, `strain` ...). The material was there all
#    along, written in the vocabulary the store does have.
# ============================================================================
"""Which web a fact is in."""
from __future__ import annotations

from warp2.store.small_kg.webs import NAMES as PLAIN_WEBS
from warp2.store.small_kg.webs import PLAIN

# Intention: the rules, in order. Each is a plain SQL test over one fact row,
# so the same words decide a count, a new arrival and a crossing.
# Intention (BUILD_LOG 1656c): the webs' rules as plain parts (small_kg/webs.py PLAIN - what each rule tests, in
# the order they are tried), and the webs in that order.
RULES: tuple = PLAIN
WEBS: tuple = PLAIN_WEBS

# Intention: who fills each web, in plain words, so the keeper can say whose
# job a starved web was instead of only that it is empty.
FED_BY: dict = {
    "semantic": "refine_terms — the words and points the machine distils each pass",
    "structural": "index_tree — the code tree, what contains and depends on what",
    "provenance": "every write — what each fact was derived from, and its evidence",
    "action": "compose_recipes, discover_skills, hunt_proofs — recipes, skills and what practises them",
    "training": "record_build_block and the side steps — the contrastive blocks",
    "logic": "learn_logic — the logic tags between concepts, proofs and domains",
    "problem": "the gate's refusals — every refused write is an incident",
    "karma": "the same refusals, counted per target, and the run's balance (web_keeper)",
    "lens": "build_context and what the reading did — the learned context weights (web_keeper)",
    "other": "nothing — a fact no rule has placed yet",
}


def of_fact(subject: str, relation: str, attr: str | None = None) -> str:
    """The web one fact is in, in Python, by the same rules.

    Intention: the cockpit counts with SQL; a caller holding a single fact
    asks here. Both read the same list above.
    """
    subject, relation, attr = str(subject or ""), str(relation or ""), str(attr or "")

    def like(text: str, prefix: str) -> bool:
        """Intention: whether the text starts with the prefix; the one test this function uses for every part of
        a fact.
        """
        return text.startswith(prefix)

    # Intention: a web's own subject (`web:training`) belongs to that web, so
    # what the web learns from outside about itself lands where it asked.
    if subject.startswith("web:") and subject.split(":", 1)[1] in WEBS:
        return subject.split(":", 1)[1]
    if like(attr, "logic:") or relation == "contradicts":
        return "logic"
    if attr == "refusals" or like(attr, "refused_for:") or subject in ("warp2:door", "warp2:karma"):
        return "karma"
    if (like(subject, "config:") or like(attr, "performance:") or like(attr, "trials:")
            or subject == "warp2:lens"):
        return "lens"
    if like(subject, "incident:") or like(subject, "problem:"):
        return "problem"
    if any(like(subject, p) for p in ("block:", "visual:", "image:")):
        return "training"
    if any(like(subject, p) for p in ("recipe:", "skill:", "proof:", "procedural:", "motif:")):
        return "action"
    if relation in ("contains", "depends_on", "defines") or like(subject, "area:") or like(subject, "project:"):
        return "structural"
    if relation in ("derives", "supports", "triggers", "invalidates", "updates"):
        return "provenance"
    return "semantic"


def counts(store, since: str = "") -> dict:
    """How many live facts each web holds — and, with `since`, how many arrived after that time."""
    held, today, _new = counts_and_today(store, since)
    return today if since else held


def counts_and_today(store, since: str = "") -> tuple[dict, dict, int]:
    """Both counts in one pass: every live fact by web, and those written since `since` (BUILD_LOG 1656c: counted
    on the small KG's codes a page at a time, the edge's rows by the same rules)."""
    from warp2.store.small_kg import webs
    kg = store.kg
    with kg._lock:
        kg.catch_up()
        code = webs.since_code(since)
        held, today = webs.counts(kg, code) if kg.rows is not None else ({w: 0 for w in WEBS}, {w: 0 for w in WEBS})
        for row in kg.edge.rows.values():
            if row.get("valid_to") is not None or row.get("reason") is not None:
                continue
            web = webs.row_web(row.get("subject"), row.get("relation"), row.get("attr"))
            held[web] = held.get(web, 0) + 1
            if since and str(row.get("recorded_at") or "") >= since:
                today[web] = today.get(web, 0) + 1
    held = {name: int(held.get(name, 0)) for name in WEBS}
    today = {name: int(today.get(name, 0)) for name in WEBS}
    return held, today, sum(today.values()) if since else 0


def live_by_web(store, since: str = "", subjects=None) -> dict:
    """{thing: {old web: how many of its live facts are in it}}.

    Intention: the old webs were never stored as lists — a fact's web is
    worked out by the rules. So the whole of their structure is this count,
    read by the rules themselves. With `since`, only things with a fact
    recorded since then; with `subjects`, only those things.

    Intention (Andrew, 2026-11-14 11:16: the connection web "will be there and
    working when we get the new kg into the warp"; BUILD_LOG 1638c): moved here
    from warp2/webs/eat_old.py, so the connection web asks the KG only through
    the store's own package. BUILD_LOG 1656c: answered from the small KG, on its
    codes (small_kg/webs.py by_subject), and from the edge's rows by the same rules.
    """
    from warp2.store.small_kg import webs
    kg = store.kg
    with kg._lock:
        kg.catch_up()
        codes = None
        if subjects is not None:
            subjects = {str(s) for s in subjects}
            codes = {kg.code(s) for s in subjects} - {None}
        code = webs.since_code(since)
        out = webs.by_subject(kg, codes, code) if kg.rows is not None else {}
        fresh = {str(row["subject"]) for row in kg.edge.rows.values()
                 if since and str(row.get("recorded_at") or "") >= since}
        for row in kg.edge.rows.values():
            subject = str(row.get("subject"))
            if row.get("valid_to") is not None or row.get("reason") is not None:
                continue
            if subjects is not None and subject not in subjects:
                continue
            if since and subject not in fresh and subject not in out:
                continue
            web = webs.row_web(subject, row.get("relation"), row.get("attr"))
            out.setdefault(subject, {})[web] = out.get(subject, {}).get(web, 0) + 1
        return out


def same_name_meetings(store, since: str = "") -> list:
    """Intention: every same-name meeting the old joins wrote: (thing, the web it met in, the other thing) - moved
    here from warp2/webs/eat_old.py with live_by_web (BUILD_LOG 1638c)."""
    return [(str(r["subject"]), str(r["attr"]).split(":", 1)[1], str(r["value"]))
            for r in store.facts(attr_begins="same_name_in:", since=since or None)]
