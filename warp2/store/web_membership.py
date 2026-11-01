# WARP2/warp2/store/web_membership.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/web_membership.py
#  Used by   : warp2/ui/web_counts.py (what the cockpit counts),
#              warp2/store/web_keeper.py, warp2/store/web_joins.py,
#              warp2/store/tests/test_web_membership.py.
#  Uses      : nothing but the store's own fact view (read only).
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
#  User intention (Andrew, 2026-09-20): "We need to make sure there are
#    systems to fill out each web that run each run." The webs read empty
#    because they were being counted by relation names the store does not
#    have (`trains`, `practices`, `strain` ...). The material was there all
#    along, written in the vocabulary the store does have.
# ============================================================================
"""Which web a fact is in."""
from __future__ import annotations

# Intention: the rules, in order. Each is a plain SQL test over one fact row,
# so the same words decide a count, a new arrival and a crossing.
RULES: tuple = (
    ("logic", "attr LIKE 'logic:%' OR relation = 'contradicts' OR subject = 'web:logic'"),
    ("karma", "attr = 'refusals' OR attr LIKE 'refused_for:%' OR subject = 'warp2:door' "
              "OR subject = 'warp2:karma' OR subject = 'web:karma'"),
    ("lens", "subject LIKE 'config:%' OR attr LIKE 'performance:%' OR attr LIKE 'trials:%' "
             "OR subject = 'warp2:lens' OR subject = 'web:lens'"),
    ("problem", "subject LIKE 'incident:%' OR subject LIKE 'problem:%' OR subject = 'web:problem'"),
    ("training", "subject LIKE 'block:%' OR subject LIKE 'visual:%' OR subject LIKE 'image:%' "
                 "OR subject = 'web:training'"),
    ("action", "subject LIKE 'recipe:%' OR subject LIKE 'skill:%' OR subject LIKE 'proof:%' "
               "OR subject LIKE 'procedural:%' OR subject LIKE 'motif:%' OR subject = 'web:action'"),
    ("structural", "relation IN ('contains','depends_on','defines') OR subject LIKE 'area:%' "
                   "OR subject LIKE 'project:%' OR subject = 'web:structural'"),
    ("provenance", "relation IN ('derives','supports','triggers','invalidates','updates') "
                   "OR subject = 'web:provenance'"),
    ("semantic", "1=1"),
)

WEBS: tuple = tuple(name for name, _ in RULES) + ("other",)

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


def case(column: str = "web") -> str:
    """The rules as one SQL CASE expression.

    Intention: the order of the rules IS the resolution of overlap — a fact
    that two rules would take belongs to the first. Written once here so a
    count, an arrival and a crossing can never disagree.
    """
    parts = " ".join(f"WHEN {test} THEN '{name}'" for name, test in RULES)
    return f"CASE {parts} ELSE 'other' END AS {column}"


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
    where = "valid_to IS NULL" + (" AND recorded_at >= ?" if since else "")
    args = (since,) if since else ()
    rows = store.view.query(
        f"SELECT {case()}, count(*) AS count FROM fact WHERE {where} GROUP BY web", args)
    held = {name: 0 for name in WEBS}
    for row in rows:
        held[str(row.get("web") or "other")] = int(row.get("count", 0) or 0)
    return held


def counts_and_today(store, since: str = "") -> tuple[dict, dict, int]:
    """Single-pass query for both total live facts and today's new facts across all webs."""
    if not since:
        held = counts(store)
        return held, {k: 0 for k in WEBS}, 0
    q = (f"SELECT {case()}, count(*) AS total_count, "
         f"count(CASE WHEN recorded_at >= ? THEN 1 END) AS today_count "
         f"FROM fact WHERE valid_to IS NULL GROUP BY web")
    rows = store.view.query(q, (since,))
    held = {name: 0 for name in WEBS}
    today = {name: 0 for name in WEBS}
    total_new = 0
    for row in rows:
        w = str(row.get("web") or "other")
        c_tot = int(row.get("total_count", 0) or 0)
        c_tod = int(row.get("today_count", 0) or 0)
        held[w] = c_tot
        today[w] = c_tod
        total_new += c_tod
    return held, today, total_new
