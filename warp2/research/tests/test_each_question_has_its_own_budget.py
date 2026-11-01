# WARP2/warp2/research/tests/test_each_question_has_its_own_budget.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/research/tests/test_each_question_has_its_own_budget.py
#  Used by   : pytest.
#  Uses      : warp2/research/{need,look,governor}.py, warp2/store/store.py.
#  Description:
#    Each question gets its own lookups: one question about a file spending
#    its budget does not stop another about the same file. A refusal to look
#    (cooling down) is not a try. And a question about a concept is judged by
#    the question, not refused because the concept's id is a hash.
#  User intention (Andrew): "when something that it has looked up a lot then
#    don't look it up again ... only look up when not looked up in a while."
#    2026-10-09, "ok lets get it done" — fix 5.3 of
#    claude/warp2_fix_plan_2026_10_09.md (check D5: questions were set down
#    without ever being looked up, then the make stage said the research was in).
# ============================================================================
from __future__ import annotations

from warp2.research.tests.test_looking_things_up import GOOD, _world


def test_one_question_spending_its_budget_does_not_stop_another(tmp_path):
    """Intention: 3 lookups per 30 minutes was per file — all its questions shared it."""
    asked = []
    store, needs, look = _world(tmp_path, fetch=lambda q: asked.append(q) or [])
    first = needs.raise_need("pkg/thing.py", "how should the shrink guard behave")["need"]
    second = needs.raise_need("pkg/thing.py", "which lock does the writer take first")["need"]
    for _ in range(4):
        look.about(first)
    look.about(second)
    assert asked[-1] == "which lock does the writer take first"


def test_a_refusal_is_not_a_try(tmp_path):
    """Intention: a question cooling down was counted as tried, and set down unlooked."""
    store, needs, look = _world(tmp_path, fetch=lambda q: [])
    need = needs.raise_need("pkg/thing.py", "how should the shrink guard behave")["need"]
    for _ in range(3):
        look.about(need)
    tried = int(store.current(subject=need, attr="attempts")[0]["value"])
    look.about(need)  # cooling down now
    assert int(store.current(subject=need, attr="attempts")[0]["value"]) == tried


def test_a_question_about_a_hashed_concept_is_looked_up(tmp_path):
    """Intention: "concept:<hex>" questions were always refused as raw hashes."""
    asked = []
    store, needs, look = _world(tmp_path, fetch=lambda q: asked.append(q) or [GOOD])
    need = needs.raise_need("concept:" + "ab12" * 8, "what does retrieval as a decision mean")["need"]
    look.about(need)
    assert asked == ["what does retrieval as a decision mean"]
