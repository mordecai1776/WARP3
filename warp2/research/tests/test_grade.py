# WARP3/warp2/research/tests/test_grade.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_grade.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : warp2/research/{look,grade,need}.py, warp2/tags/grounding.py,
#              warp2/store/store.py, warp2/record/evidence.py.
#  Description:
#    A finding is written "not known", every source is kept with how much it
#    is about the question, and a review that passes raises the finding, its
#    sources and its concepts to "checked"; the catch-up grades what was
#    written before by what its review said.
#  User intention (Andrew, 2026-09-25): chose "grade after review" — "of
#    course most are nonsense they go to training".
# ============================================================================
from __future__ import annotations

from warp2.research.on_topic import rarity, share

ASKED = ["what are the key principles and best practices for observer pattern in skills",
         "what are the key principles and best practices for bellman ford algorithm in skills",
         "what are the key principles and best practices for texture baking in blender",
         "what is the usual way to do the build of a rollback and recovery plan"]
BELLMAN = ASKED[1]
ON = "The Bellman-Ford algorithm computes shortest paths from one source; it handles negative weights. "
OFF = "Automation describes a wide range of technologies that reduce human intervention in processes. "


def _world(tmp_path, pages):
    """Intention: a store with the other questions in it, and a look that fetches these pages."""
    from warp2.record.evidence import Evidence
    from warp2.research.look import Look
    from warp2.research.need import Needs
    from warp2.store.store import Store
    store = Store(tmp_path / "state", run="grade", view_path=tmp_path / "view.sqlite3")
    for i, q in enumerate(ASKED):
        store.assert_fact(f"need:other{i}", "has", attr="question", value=q)
    store.assert_fact("skills/bellman_ford.py", "has", attr="user_intention", value="shortest paths")
    need = Needs(store).raise_need("skills/bellman_ford.py", BELLMAN)["need"]
    return store, Look(store, evidence=Evidence(tmp_path / "evidence"), fetch=lambda q: pages), need


def test_the_share_measures_how_much_a_source_is_about_the_question():
    """Intention: the question's own words weigh most; a page on them scores higher than one off them."""
    weight = rarity(ASKED)
    assert weight["bellman"] > weight["practice"]
    assert share(ON, BELLMAN, weight) > 0.5 > share(OFF, BELLMAN, weight)


def test_every_source_is_kept_graded_not_known_until_review_passes(tmp_path):
    """Intention: nothing is thrown away; the finding is "not known"; passing review makes it "checked"."""
    from warp2.research import grade
    from warp2.tags import grounding as g
    pages = [{"url": "https://en.wikipedia.org/wiki/Automation", "text": OFF * 8},
             {"url": "https://en.wikipedia.org/wiki/Bellman-Ford", "text": ON * 8}]
    store, look, need = _world(tmp_path, pages)
    done = look.about(need)
    assert done["found"] is True and len(done["kept"]) == 2
    shares = {k["url"]: k["on_topic"] for k in done["kept"]}
    assert shares["https://en.wikipedia.org/wiki/Bellman-Ford"] > shares["https://en.wikipedia.org/wiki/Automation"]
    finding = grade.findings_of(store, need)[0]
    assert {g.of(f) for f in grade.facts_of(store, finding)} == {g.NOT_KNOWN}
    assert grade.passed(store, need) > 0
    assert {g.of(f) for f in grade.facts_of(store, finding)} == {g.CHECKED}
    assert grade.passed(store, need) == 0
    store.close()


def test_the_catch_up_grades_old_findings_by_their_review(tmp_path):
    """Intention: a finding written "checked" before this rule goes back to "not known"; one passed by review is "checked"; once only."""
    from warp2.research import grade
    from warp2.tags import grounding as g
    store, look, need = _world(tmp_path, [{"url": "https://en.wikipedia.org/wiki/Bellman-Ford", "text": ON * 8}])
    with store.as_source(g.CHECKED):
        store.assert_fact("finding:old", "has", attr="kind", value="finding")
        store.assert_fact("finding:old", "derives", need)
    assert grade.catch_up(store) > 0
    assert {g.of(f) for f in grade.facts_of(store, "finding:old")} == {g.NOT_KNOWN}
    assert grade.catch_up(store) == 0
    store.close()
