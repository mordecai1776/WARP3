# WARP3/warp2/store/tests/test_projects.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_projects.py
#  Used by   : pytest.
#  Uses      : warp2/store/projects.py.
#  Description:
#    Projects held to two things: an area is a stated intention with a home,
#    and "built" is a question about the folder rather than about a claim.
#  User intention (Andrew, 2026-07-12):
#    "Place all projects like APEX in folders in the warp folder." "It goes
#    into the kg like everything else."
# ============================================================================
from __future__ import annotations

from warp2.store.projects import CARD, Projects
from warp2.store.store import Store


def _projects(tmp_path):
    root = tmp_path / "tree"
    root.mkdir()
    store = Store(tmp_path / "state", run="proj", view_path=tmp_path / "view.sqlite3")
    return root, store, Projects(store, root)


def test_a_project_is_facts_and_a_card_that_agrees_with_them(tmp_path):
    """Intention: the card is the live readable face and the store is the
    truth. It is rewritten from the facts every time, so it cannot say
    something the store does not."""
    root, store, projects = _projects(tmp_path)
    projects.open("MiniAPEX", intention="a compact APEX prototype")
    projects.add_area("MiniAPEX", "Input Representation",
                      "convert arbitrary files into fixed-size representations")
    card = (root / "projects" / "miniapex" / CARD).read_text(encoding="utf-8")
    assert "# Project: MiniAPEX" in card
    assert "a compact APEX prototype" in card
    assert "convert arbitrary files" in card
    assert "| no |" in card
    assert store.current(subject="project:miniapex", attr="kind")[0]["value"] == "project"


def test_the_intention_reaches_the_artifact_not_only_the_area(tmp_path):
    """THE FIRST FILE WARP EVER BUILT, PREVENTED.

    Intention: that file passed every clause and had nothing to do with what it
    was for, because `build` never passed an intention for the check to work
    against. The intention is stated about the ARTIFACT as well, because that
    is the subject the gate and the loop will be looking at.
    """
    root, store, projects = _projects(tmp_path)
    projects.open("APEX")
    made = projects.add_area("APEX", "Input Representation",
                             "convert arbitrary modalities into fixed-size representations")
    stated = store.current(subject=made["artifact"], attr="user_intention")
    assert stated and "arbitrary modalities" in stated[0]["value"]
    assert store.current(subject=made["artifact"], attr="for_area")[0]["value"] == made["area"]


def test_built_means_the_file_is_there(tmp_path):
    """Intention: not that a fact says so. The store can hold a claim the disk
    does not agree with, and every question an area asks is really a question
    about the disk."""
    root, store, projects = _projects(tmp_path)
    projects.open("APEX")
    made = projects.add_area("APEX", "Shrink Guard", "hold the number at one")
    assert projects.state("APEX")["built"] == 0
    # A claim in the store changes nothing.
    store.assert_fact(made["artifact"], "has", attr="status", value="BUILT")
    assert projects.state("APEX")["built"] == 0
    path = root / made["artifact"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("def hold(n):\n    return max(1, n)\n", encoding="utf-8")
    assert projects.state("APEX")["built"] == 1
    assert projects.state("APEX")["share_built"] == 1.0


def test_a_project_can_be_set_aside_without_being_finished(tmp_path):
    # Intention: WARP had no way to say "not now" that was not "never", and the
    # reason travels with the decision.
    root, store, projects = _projects(tmp_path)
    projects.open("UHE", intention="unified holographic encoding")
    projects.hold("UHE", "waiting on the encoding question")
    assert projects.state("UHE")["state"] == "held"
    assert store.current(subject="project:uhe",
                         attr="held_because")[0]["value"].startswith("waiting")


def test_areas_with_nothing_realising_them_become_build_work(tmp_path):
    """THE DETECTOR THAT POINTS THE LOOP OUTWARD.

    Intention: every other detector asks a question about the system's own
    tree, and a loop with only those improves its own scaffolding forever. This
    is the first real reason to build anything, and it ranks above the rest.
    """
    from warp2.work import sources
    root, store, projects = _projects(tmp_path)
    projects.open("APEX", intention="the architecture")
    projects.add_area("APEX", "Input Representation", "convert arbitrary modalities")
    projects.add_area("APEX", "Shrink Guard", "hold the number at one")
    found = sources.unbuilt_areas(projects)
    assert len(found) == 2
    assert {item["kind"] for item in found} == {"build"}
    assert sources.BASE_RANK["build"] > sources.BASE_RANK["test"]
    assert "realises" in found[0]["verification"]


def test_a_project_is_joined_to_its_folder_so_the_walk_can_reach_its_code(tmp_path):
    """THE ONE MISSING EDGE, MEASURED ON 2026-08-31.

    Intention: the indexer states `folder contains file` for every file it
    reads, and a project stated its home as an ATTRIBUTE — a string nothing
    walks. So `project:x` had zero structural links to x's own code, the
    context slice's structural walk reached nothing, and every slice fell back
    to tag co-occurrence with other queue tickets. Sixty attempts, none closed.
    One relation closes it.
    """
    root, store, projects = _projects(tmp_path)
    projects.open("MiniAPEX", intention="a compact APEX prototype")
    reached = [fact["object"] for fact
               in store.current(subject="project:miniapex", relation="contains")]
    assert "projects/miniapex" in reached
    # And the walk gets from the project to a file, which is the whole point.
    (root / "projects" / "miniapex" / "thing.py").write_text(
        "def hold(number):\n    return max(1, number)\n", encoding="utf-8")
    from warp2.store.index import Indexer
    Indexer(store, root).index()
    walked = {fact["object"] for fact
              in store.related("project:miniapex", ("contains",), depth=3)}
    assert "projects/miniapex/thing.py" in walked


def test_the_folder_is_not_reported_as_an_area(tmp_path):
    """Intention: a project contains its areas AND its folder, and only one of
    those is an area. Decided by the name, so the join above cannot show up in
    the card as an area with no intention and no artifact."""
    root, store, projects = _projects(tmp_path)
    projects.open("MiniAPEX", intention="a compact APEX prototype")
    projects.add_area("MiniAPEX", "Input Representation", "convert files")
    areas = projects.areas("MiniAPEX")
    assert [row["name"] for row in areas] == ["Input Representation"]


def test_the_join_is_backfilled_for_projects_opened_before_it_existed(tmp_path):
    """Intention: THE BACKFILL IS PART OF THE MECHANISM, NOT A SCRIPT. Six live
    projects predate the edge, and a repair that lives in a one-off script is a
    repair nobody runs on the next machine. Asserting a claim already true
    costs one fact, so it is safe on every pass and needs no memory."""
    root, store, projects = _projects(tmp_path)
    projects.open("MiniAPEX", intention="a compact APEX prototype")
    for fact in store.current(subject="project:miniapex", relation="contains"):
        store.invalidate(fact["key"], reason="pretending this predates the join")
    assert not store.current(subject="project:miniapex", relation="contains")
    assert projects.join_homes()["joined"] == ["projects/miniapex"]
    assert store.current(subject="project:miniapex", relation="contains")
    # Idempotent: a second call has nothing left to say.
    assert projects.join_homes()["joined"] == []
