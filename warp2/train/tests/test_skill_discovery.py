# WARP2/warp2/train/tests/test_skill_discovery.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_skill_discovery.py
#  Used by   : pytest.
#  Uses      : warp2/train/{bible,discovery,proving}.py, warp2/store/store.py.
#  Description:
#    Where a new skill comes from: a researched concept, a proven recipe, or a
#    failure that keeps happening — each becomes a declared skill with a
#    contract, and none is invented from nothing.
#  User intention (Andrew):
#    "it should be training on and looking for new skills the same way it
#    should be always be doing that for code that part should always be trying
#    to expand its abalities." A machine whose skill list only a person can
#    extend has a ceiling somebody has to notice.
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train import bible
from warp2.train.bible import Skill, register_skill
from warp2.train.discovery import SkillSeeker
from warp2.train.proving import Proving, UNPROVEN


def test_discover_skills_from_concepts(tmp_path):
    store = Store(tmp_path / "store")
    # Assert a research concept in the store
    store.assert_fact(
        "concept:vector_indexing",
        "has",
        attr="definition",
        value="Index high-dimensional vectors with cosine similarity and nearest neighbor retrieval.",
    )
    store.assert_fact(
        "concept:vector_indexing",
        "has",
        attr="name",
        value="vector_indexing",
    )

    seeker = SkillSeeker(store, root=tmp_path)
    discovered = seeker.discover_skills(limit=5)
    names = [s["name"] for s in discovered]
    assert "vector_indexing" in names

    # Check that skill is in the Skill Bible
    skill = bible.named("vector_indexing")
    assert skill is not None
    assert "cosine similarity" in skill.intention or "vector" in skill.intention

    # Check that skill fact was asserted into the store
    facts = store.current(subject="skill:vector_indexing", attr="intention")
    assert len(facts) > 0


def test_discover_skills_from_recipes(tmp_path):
    store = Store(tmp_path / "store")
    # Assert a recipe fact in the store
    recipe_code = """
def clamp(val, low, high):
    return max(low, min(val, high))
"""
    store.assert_fact("recipe:clamp_helper", "has", attr="code", value=recipe_code)
    store.assert_fact("recipe:clamp_helper", "has", attr="summary", value="Clamp a number to a bounded range")

    seeker = SkillSeeker(store, root=tmp_path)
    discovered = seeker.discover_skills(limit=5)
    names = [s["name"] for s in discovered]
    assert any("clamp" in s for s in names)

    matched = [s for s in names if "clamp" in s][0]
    skill = bible.named(matched)
    assert skill is not None


def test_discover_skills_from_failures(tmp_path):
    store = Store(tmp_path / "store")
    # Assert repeated complaint
    for i in range(4):
        store.assert_fact(
            f"work:test:{i}",
            "has",
            attr="last_complaint",
            value="TypeError: 'NoneType' object is not subscriptable in parse_packet",
        )

    seeker = SkillSeeker(store, root=tmp_path)
    discovered = seeker.discover_skills(limit=5)
    names = [s["name"] for s in discovered]
    assert any("typeerror" in s for s in names)


def test_store_skills_integrate_with_proving(tmp_path):
    store = Store(tmp_path / "store")
    store.assert_fact(
        "concept:sliding_window",
        "has",
        attr="definition",
        value="Maintain a sliding window of items over a stream or sequence.",
    )

    seeker = SkillSeeker(store, root=tmp_path)
    seeker.discover_skills(limit=5)

    proving = Proving(store)
    standing = proving.standing("model_alpha", "sliding_window")
    assert standing["described"] is True
    assert standing["level"] == UNPROVEN
    assert standing["attempts"] == 0

    # Record a pass
    updated = proving.record("model_alpha", "sliding_window", passed=True)
    assert updated["passes"] == 1
    assert updated["score"] > 0.0


def test_more_nouns_are_not_named_while_the_named_ones_sit_untried(tmp_path):
    """Intention: MEASURED ON THE LIVE STORE, 2026-09-10 — 308 skills in the
    bible, 30 named in a single day from web concepts, not one ever attempted.
    Andrew's directive is mastery first: repeat a task until it is mastered,
    everything else waits, and naming a skill is not waiting.

    The gate sits on the CONCEPT source alone. The other three are grounded in
    something that happened — a recipe that passed, a failure that recurred,
    two skills that were practised — and they keep working."""
    store = Store(tmp_path / "store")
    seeker = SkillSeeker(store, root=tmp_path)
    store.assert_fact("concept:quill_indexing", "has", attr="definition",
                      value="Index high-dimensional quills with nearest neighbour retrieval.")

    assert seeker.standing_of_the_bible() == (0, 0)
    assert seeker._discover_from_concepts(limit=3), "an empty bible should not be held back"

    # Now one skill is described and nothing has been attempted: the backlog is
    # bigger than the body of work, so no more nouns.
    waiting, worked = seeker.standing_of_the_bible()
    assert waiting > worked, (waiting, worked)
    store.assert_fact("concept:quill_window", "has", attr="definition",
                      value="Maintain a sliding window of quills over a stream.")
    assert seeker._discover_from_concepts(limit=3) == []

    # Practise what is there, and it lets go by itself.
    for fact in list(store.current(attr="described")):
        if str(fact["subject"]).startswith("skill:"):
            store.assert_fact(str(fact["subject"]), "has", attr="attempted", value="1")
    waiting, worked = seeker.standing_of_the_bible()
    assert waiting <= worked, (waiting, worked)
    assert seeker._discover_from_concepts(limit=3), "practice should reopen discovery"
    store.close()


def test_the_backlog_is_counted_from_the_store_not_the_registry(tmp_path):
    """Intention: `bible.every()` is process-wide — a skill registered by any
    other machine in this process is in it. A count taken from there says
    nothing about what THIS record has worked through."""
    store = Store(tmp_path / "store")
    seeker = SkillSeeker(store, root=tmp_path)
    # Intention: PUT THE REGISTRY BACK. It is process-wide, so a skill left in
    # it by one test is a skill every later test in the run can see — which is
    # the very confusion this test is about.
    before = dict(bible.SKILLS)
    try:
        register_skill(Skill(name="belongs_to_no_store", intention="registered elsewhere",
                             decided_by="by_contract", contract="build", after=(),
                             practice=("practise it",)))
        assert seeker.standing_of_the_bible() == (0, 0), \
            "a registry entry is not this store's backlog"
    finally:
        bible.SKILLS.clear()
        bible.SKILLS.update(before)
    store.close()


def test_a_store_that_cannot_answer_does_not_mean_the_skill_is_missing():
    """Intention: the existence check swallowed its own read, so a store that
    could not answer was read as "no such skill" — and the answer to that is
    ANOTHER SKILL, in the very function that was fixed on 2026-09-10 for
    minting skills nobody asked for. Not knowing is not permission.
    """
    from warp2.train import bible
    from warp2.train.discovery import SkillSeeker

    class Refuses:
        def current(self, **_kwargs):
            raise RuntimeError("view is closed")

    saved = dict(bible.SKILLS)
    try:
        bible.SKILLS.clear()
        for name in ("alpha_step", "beta_step"):
            bible.register_skill(bible.Skill(
                name=name, intention=f"do {name}", decided_by=bible.BY_CONTRACT,
                contract="practice", practice=[f"practise {name}"]))

        seeker = SkillSeeker(store=Refuses())
        seeker._has_been_practised = lambda _name: True
        made = seeker._discover_composite_skills(limit=5)

        assert made == [], "a composite was minted while the store could not be read"
        assert not [n for n in bible.SKILLS if n.startswith("composite_")]
    finally:
        bible.SKILLS.clear()
        bible.SKILLS.update(saved)
