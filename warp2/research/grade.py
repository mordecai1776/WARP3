# WARP3/warp2/research/grade.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/grade.py
#  Used by   : warp2/make/research_review.py (a finding that passes review is
#              graded "checked"; the catch-up the first time it runs).
#  Uses      : warp2/tags/grounding.py (the ladder), the store.
#  Description:
#    What a finding is graded, and when that changes. A finding is written
#    "not known" (warp2/research/look.py): nothing but a search stands behind
#    it. When every model's review passes it, its facts — the finding, the
#    sources behind it, the concepts drawn from it — are stated again as
#    "checked". A grade is kept from a fact's first statement, so changing one
#    ends the fact and states it again; the history keeps both.
#  User intention (Andrew, 2026-09-25): chose "grade after review": every
#    finding, nonsense included, still goes to review and training, but until
#    it passes it cannot outrank real knowledge in a model's context. "of
#    course most are nonsense they go to training."
# ============================================================================
from __future__ import annotations

from warp2.tags import grounding

# Intention: the one mark that says the catch-up has been done on this store.
CAUGHT_UP = ("research:grades", "caught_up")


def facts_of(store, finding: str) -> list:
    """Every live fact a finding stands for: its own, its sources', its concepts'.

    Intention: the same three things look.py writes for a finding, found the
    way it wrote them — the finding's own facts, each source that `supports`
    it (and that source's own facts), and each concept it `derives`.
    """
    found = list(store.current(subject=finding))
    for fact in store.current(relation="supports", obj=finding):
        found.append(fact)
        found += list(store.current(subject=fact["subject"], relation="has"))
    for fact in store.current(subject=finding, relation="derives"):
        if str(fact.get("object") or "").startswith("concept:"):
            found += list(store.current(subject=fact["object"]))
    seen, out = set(), []
    for fact in found:
        if fact["key"] not in seen:
            seen.add(fact["key"])
            out.append(fact)
    return out


def restate(store, facts: list, level: int, why: str) -> int:
    """State each fact again at this grade; how many changed.

    Intention: only facts not already at the grade; the old statement is
    ended with the reason, so "why was this checked" stays answerable.
    """
    changed = 0
    for fact in facts:
        if grounding.of(fact) == level:
            continue
        value = store.payload(fact) if fact.get("evidence") else fact.get("value")
        store.invalidate(fact["key"], reason=why)
        with store.as_source(level):
            store.assert_fact(fact["subject"], fact["relation"], fact.get("object"),
                              attr=fact.get("attr"), value=value, confidence=fact.get("confidence"))
        changed += 1
    return changed


def findings_of(store, need: str) -> list:
    """Intention: the findings that answer one need."""
    return [str(f["subject"]) for f in store.current(relation="derives", obj=need)
            if str(f["subject"]).startswith("finding:")]


def passed(store, need: str) -> int:
    """Intention: a need whose finding passed review — its facts graded "checked". How many changed."""
    return sum(restate(store, facts_of(store, f), grounding.CHECKED, f"{need} passed review")
               for f in findings_of(store, need))


def catch_up(store) -> int:
    """Once per store: every finding graded by what its review said. How many facts changed.

    Intention: findings written between the grading and this rule were stated
    "checked" on the strength of a search alone; they go back to "not known".
    One already passed by review is "checked". Marked when done, so it runs once.
    """
    subject, attr = CAUGHT_UP
    if store.current(subject=subject, attr=attr):
        return 0
    changed = 0
    for fact in store.current(attr="kind", value="finding"):  # BUILD_LOG 932: narrow
        finding = str(fact["subject"])
        needs = [str(f["object"]) for f in store.current(subject=finding, relation="derives")
                 if str(f.get("object") or "").startswith("need:")]
        passed_before = any(str((store.current(subject=n, attr="reviewed") or [{}])[0].get("value")) == "passed"
                            for n in needs)
        # Intention: one that passed review before this rule keeps "checked";
        # every other one waits for its review as "not known".
        level, why = ((grounding.CHECKED, "passed review before grading waited for it") if passed_before
                      else (grounding.NOT_KNOWN, "graded after review, and not reviewed yet"))
        changed += restate(store, facts_of(store, finding), level, why)
    store.assert_fact(subject, "has", attr=attr, value=str(changed))
    return changed
