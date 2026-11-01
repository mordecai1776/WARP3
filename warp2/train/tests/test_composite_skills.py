# WARP2/warp2/train/tests/test_composite_skills.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_composite_skills.py
#  Used by   : pytest.
#  Uses      : warp2/train/{bible,discovery}.py, warp2/store/store.py.
#  Description:
#    Skills made out of skills: a composite is discovered from the ones already
#    proven, declared in the bible, and joined to its parts in the store.
#  User intention (Andrew):
#    "codes built out of codes and skills made out of skills that do the same."
#    A machine that can only learn flat skills stops at the first thing that
#    needs two of them, so the composite has to be a real declared skill with
#    real parts, not a label over a list.
# ============================================================================
from warp2.store.store import Store
from warp2.train import bible
from warp2.train.bible import Skill, register_skill
from warp2.train.discovery import SkillSeeker
import pytest


@pytest.fixture(autouse=True)
def clean_bible_skills():
    orig = dict(bible.SKILLS)
    yield
    bible.SKILLS.clear()
    bible.SKILLS.update(orig)


def test_composite_skill_discovery_and_kg_links(tmp_path):
    store = Store(tmp_path / "store")

    # Register two base skills in bible
    skill_a = Skill(
        name="data_filtering",
        intention="filter invalid records from input datasets",
        decided_by=bible.BY_CONTRACT,
        contract="build",
        after=("syntax",),
    )
    skill_b = Skill(
        name="bounded_cache",
        intention="maintain a bounded in-memory cache",
        decided_by=bible.BY_CONTRACT,
        contract="build",
        after=("syntax",),
    )
    register_skill(skill_a)
    register_skill(skill_b)

    seeker = SkillSeeker(store, root=tmp_path)
    discovered = seeker._discover_composite_skills(limit=5, candidates=[skill_a, skill_b])
    assert len(discovered) > 0

    comp = [s for s in discovered if "data_filtering" in s["name"] and "bounded_cache" in s["name"]]
    assert len(comp) == 1
    comp_spec = comp[0]
    comp_name = comp_spec["name"]

    # Verify attributes
    assert comp_spec["composite"] is True
    assert set(comp_spec["after"]) == {"data_filtering", "bounded_cache"}
    assert set(comp_spec["composed_of"]) == {"data_filtering", "bounded_cache"}

    # Verify registration in Skill Bible
    skill_in_bible = bible.named(comp_name)
    assert skill_in_bible is not None
    assert set(skill_in_bible.after) == {"data_filtering", "bounded_cache"}

    # Verify Knowledge Graph facts
    subject = f"skill:{comp_name}"
    composite_fact = store.current(subject=subject, attr="composite")
    assert composite_fact and composite_fact[0]["value"] == "true"

    derives_facts = {f["object"] for f in store.current(subject=subject, relation="derives")}
    assert "skill:data_filtering" in derives_facts
    assert "skill:bounded_cache" in derives_facts

    depends_facts = {f["object"] for f in store.current(subject=subject, relation="depends_on")}
    assert "skill:data_filtering" in depends_facts
    assert "skill:bounded_cache" in depends_facts


def test_composite_skill_prerequisite_gating():
    # Base skills
    skill_x = Skill(name="step_x", intention="perform step X", decided_by=bible.BY_CONTRACT, after=())
    skill_y = Skill(name="step_y", intention="perform step Y", decided_by=bible.BY_CONTRACT, after=())
    comp_xy = Skill(
        name="composite_step_x_step_y",
        intention="combine step X and step Y",
        decided_by=bible.BY_CONTRACT,
        after=("step_x", "step_y"),
    )
    register_skill(skill_x)
    register_skill(skill_y)
    register_skill(comp_xy)

    # When neither is proven, composite is locked
    open_none = [s.name for s in bible.open_to([])]
    assert "composite_step_x_step_y" not in open_none
    assert "step_x" in open_none
    assert "step_y" in open_none

    # When only step_x is proven, composite is still locked
    open_one = [s.name for s in bible.open_to(["step_x"])]
    assert "composite_step_x_step_y" not in open_one
    assert "step_y" in open_one

    # When both step_x and step_y are proven, composite unlocks!
    open_both = [s.name for s in bible.open_to(["step_x", "step_y"])]
    assert "composite_step_x_step_y" in open_both


def test_multi_tier_skill_composition(tmp_path):
    store = Store(tmp_path / "store")
    # Base skills
    s1 = Skill(name="ingest_raw", intention="ingest raw json data", decided_by=bible.BY_CONTRACT, after=())
    s2 = Skill(name="normalize_schema", intention="normalize schema structure", decided_by=bible.BY_CONTRACT, after=())
    register_skill(s1)
    register_skill(s2)

    seeker = SkillSeeker(store, root=tmp_path)
    tier1 = seeker._discover_composite_skills(limit=2, candidates=[s1, s2])
    assert len(tier1) >= 1

    t1_spec = tier1[0]
    t1_name = t1_spec["name"]
    t1_skill = bible.named(t1_name)
    assert t1_skill is not None

    # Now introduce a 3rd skill: aggregate_metrics
    s3 = Skill(name="aggregate_metrics", intention="compute aggregate metrics", decided_by=bible.BY_CONTRACT, after=())
    register_skill(s3)

    # Subsequent discovery can now compose tier1 with s3!
    tier2 = seeker._discover_composite_skills(limit=5, candidates=[t1_skill, s3])
    names = [s["name"] for s in tier2]
    # Check that tier2 formulation occurred
    assert any("aggregate" in n for n in names)


def test_a_skill_nobody_has_tried_is_not_composed(tmp_path):
    """Intention: MEASURED ON THE LIVE STORE, 2026-09-10. Thirty skills were
    discovered in a day and composed within seconds of being named — this
    function's own docstring says the prerequisites must be proven first, and
    nothing enforced it. A skill that has been attempted carries an `attempted`
    count; one that has only been named does not."""
    store = Store(tmp_path / "store")
    seeker = SkillSeeker(store, root=tmp_path)

    for name in ("alpha", "beta"):
        store.assert_fact(f"skill:{name}", "has", attr="kind", value="skill")
        register_skill(Skill(name=name, intention=f"do {name}", decided_by="by_contract",
                             contract="build", after=(), practice=(f"practise {name}",)))
    assert seeker._has_been_practised("alpha") is False
    assert seeker._discover_composite_skills(limit=5) == []

    store.assert_fact("skill:alpha", "has", attr="attempted", value="3")
    store.assert_fact("skill:beta", "has", attr="attempted", value="2")
    assert seeker._has_been_practised("alpha") is True
    made = seeker._discover_composite_skills(limit=5)
    assert made, "two practised skills should compose"
    store.close()


def test_composites_do_not_all_start_with_the_same_skill(tmp_path):
    """Intention: the old walk ran i from 0 and stopped at the limit inside the
    inner loop, so every composite began with the same skill — all six on the
    live store were `composite_xyz_kindergarten_*`."""
    store = Store(tmp_path / "store")
    seeker = SkillSeeker(store, root=tmp_path)
    names = [f"s{index}" for index in range(6)]
    for name in names:
        store.assert_fact(f"skill:{name}", "has", attr="kind", value="skill")
        store.assert_fact(f"skill:{name}", "has", attr="attempted", value="1")
        register_skill(Skill(name=name, intention=f"do {name}", decided_by="by_contract",
                             contract="build", after=(), practice=(f"practise {name}",)))
    made = seeker._discover_composite_skills(limit=3)
    firsts = [spec["composed_of"][0] for spec in made]
    assert len(made) >= 2, made
    assert len(set(firsts)) == len(firsts), f"the same skill anchored more than one composite: {firsts}"
    store.close()
