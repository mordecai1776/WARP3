# WARP3/warp2/store/tests/test_carry.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_carry.py
#  Used by   : pytest.
#  Uses      : warp2/store/carry.py, warp2/store/store.py.
#  Description:
#    Holds the carry to bringing across only what was asked for, reading a huge
#    file in bites, and never importing text it scraped from the wrong place.
#  User intention (Andrew, 2026-08-27):
#    "Your intentions and what's proven, nothing else." The backlog stays in
#    WARP.
# ============================================================================
from __future__ import annotations

import json

from warp2.store.carry import carry_header_intentions, carry_outcomes, facts_of
from warp2.store.store import Store


def _graph(tmp_path, nodes):
    path = tmp_path / "graph.json"
    path.write_text(json.dumps({"nodes": nodes, "edges": []}), encoding="utf-8")
    return path


def _store(tmp_path):
    return Store(tmp_path / "state", run="carry", view_path=tmp_path / "view.sqlite3")


def test_only_the_outcomes_come_across(tmp_path):
    graph = _graph(tmp_path, [
        {"id": "n1", "status": "BUILT", "target_file": "a.py", "label": "built a"},
        {"id": "n2", "status": "NEEDS_BUILD", "target_file": "b.py", "label": "wanted"},
        {"id": "n3", "status": "LISTED", "target_file": "c.py"},
        {"id": "n4", "status": "PROVEN_WORKED", "target_file": "d.py"},
        {"id": "n5", "status": "TRIED_FAILED", "target_file": "e.py"},
    ])
    store = _store(tmp_path)
    report = carry_outcomes(store, graph)
    assert report["done"] is True
    assert report["scanned"] == 5 and report["carried"] == 3
    carried = {f["subject"]: f["value"] for f in store.current(attr="status")}
    assert carried == {"a.py": "BUILT", "d.py": "PROVEN_WORKED", "e.py": "TRIED_FAILED"}
    # Intention: 20,172 NEEDS_BUILD items are exactly what must NOT come across.
    assert store.current(subject="b.py") == []


def test_everything_carried_can_be_traced_back(tmp_path):
    graph = _graph(tmp_path, [{"id": "node_42", "status": "BUILT", "target_file": "a.py"}])
    store = _store(tmp_path)
    carry_outcomes(store, graph)
    assert store.current(subject="a.py", attr="carried_from")[0]["value"] == "node_42"


def test_a_node_about_no_file_is_carried_under_its_own_name(tmp_path):
    assert facts_of({"id": "socratic_system", "status": "BUILT"})
    assert facts_of({"id": "x", "status": "BUILT", "target_file": "real.py"})[0][0] == "has"
    assert facts_of({}) == []


def test_a_huge_file_is_read_in_bites_and_resumed(tmp_path):
    # Intention: 680 MB cannot be read inside one bounded action, and a carry
    # that restarts from the beginning after every interruption never finishes.
    # Big enough that it cannot arrive in one read — the whole point is the
    # resume, and a fixture that fits in the first buffer would not test it.
    nodes = [{"id": f"n{i}", "status": "BUILT", "target_file": f"f{i}.py",
              "label": "x" * 4000} for i in range(40)]
    graph = _graph(tmp_path, nodes)
    store = _store(tmp_path)
    first = carry_outcomes(store, graph, seconds=0.0, chunk_bytes=8192)
    assert first["done"] is False and first["offset"] > 0
    total = first["carried"]
    report = first
    for _ in range(200):
        if report["done"]:
            break
        report = carry_outcomes(store, graph, offset=report["offset"], seconds=0.0,
                                chunk_bytes=8192)
        total += report["carried"]
    assert report["done"] is True
    assert len(store.current(attr="status")) == 40


def test_carrying_twice_changes_nothing(tmp_path):
    graph = _graph(tmp_path, [{"id": "n1", "status": "BUILT", "target_file": "a.py"}])
    store = _store(tmp_path)
    carry_outcomes(store, graph)
    before = store.weight()["facts"]
    carry_outcomes(store, graph)
    assert store.weight()["facts"] == before


def test_the_user_intention_is_read_from_the_header_and_stops_there(tmp_path):
    """THE BUG THIS TEST EXISTS FOR.

    Intention: the first version matched to the end of the header with a lazy
    regex, and in a file whose header closes differently it ran on into the body
    and carried the code's own per-part notes as the user's words. A carry that
    quietly imports the wrong text is worse than one that imports nothing.
    """
    root = tmp_path / "src"
    root.mkdir()
    (root / "m.py").write_text(
        "# src/m.py\n"
        "# ============================================================\n"
        "#  User intention (Andrew):\n"
        "#    Stop is a kill switch, never a cooperative flag.\n"
        "#    It must hard-kill the process.\n"
        "# ============================================================\n"
        "from __future__ import annotations\n"
        "\n"
        "def go():\n"
        "    # Intention: this is a per-part note and is NOT the user's words.\n"
        "    return 1\n",
        encoding="utf-8",
    )
    store = _store(tmp_path)
    report = carry_header_intentions(store, root)
    assert report["with_intention"] == 1
    value = store.current(subject="m.py", attr="user_intention")[0]["value"]
    assert value == "Stop is a kill switch, never a cooperative flag. It must hard-kill the process."
    assert "per-part note" not in value


def test_a_file_without_a_stated_intention_is_counted_not_invented(tmp_path):
    root = tmp_path / "src"
    root.mkdir()
    (root / "bare.py").write_text("def go():\n    return 1\n", encoding="utf-8")
    store = _store(tmp_path)
    report = carry_header_intentions(store, root)
    assert report["files"] == 1 and report["with_intention"] == 0
    assert store.current(subject="bare.py") == []


def test_a_corrected_intention_supersedes_the_wrong_one_without_erasing_it(tmp_path):
    # Intention: the carry was run once with a broken reader. Re-running it must
    # correct the store, and the wrong value must stay visible in the history —
    # otherwise nobody can tell whether a decision was made on the bad text.
    root = tmp_path / "src"
    root.mkdir()
    file = root / "m.py"
    file.write_text("#  User intention:\n#    first reading\n", encoding="utf-8")
    store = _store(tmp_path)
    carry_header_intentions(store, root)
    file.write_text("#  User intention:\n#    corrected reading\n", encoding="utf-8")
    carry_header_intentions(store, root)
    assert store.current(subject="m.py", attr="user_intention")[0]["value"] == "corrected reading"
    values = [f["value"] for f in store.history("m.py")]
    assert "first reading" in values


def test_warps_project_cards_are_read_as_projects(tmp_path):
    """THE LAST THING WARP HOLDS THAT WARP3 CANNOT DERIVE: WHAT IT WAS BUILDING.

    Intention: the card is the readable face in both trees, so the carry is a
    read of the face rather than an excavation of a 25 GB vault. And a card
    that cannot be parsed is skipped with its reason — one unreadable file must
    not stop the others from arriving.
    """
    from warp2.store.carry import carry_projects
    from warp2.store.projects import Projects
    from warp2.store.store import Store

    old = tmp_path / "WARP" / "projects"
    (old / "MiniAPEX").mkdir(parents=True)
    (old / "MiniAPEX" / "_project.md").write_text(
        "# Project: MiniAPEX\n\n"
        "**Path:** `WARP/projects/MiniAPEX/_project.md`\n\n"
        "- **Kind:** test / prototype project\n"
        "- **Source:** `APEX/prototype_systems/MiniAPEX` (624K)\n\n"
        "A compact APEX prototype. Its information is stored dehydrated in the KG.\n\n"
        "A later paragraph that is not what it is.\n", encoding="utf-8")
    (old / "Unreadable").mkdir()
    (old / "Unreadable" / "_project.md").write_bytes(b"\xff\xfe not really text")

    root = tmp_path / "tree"
    root.mkdir()
    store = Store(tmp_path / "state", run="carry", view_path=tmp_path / "v.sqlite3")
    board = Projects(store, root)
    report = carry_projects(board, tmp_path / "WARP")

    assert [made["project"] for made in report["opened"]] == ["MiniAPEX", "Unreadable"]
    # THE FIRST prose paragraph, not the last: taking the last one gave
    # BEHEMOTH_EYE an intention about its input format, because these cards go
    # on to say a great deal after introducing themselves.
    assert board.state("MiniAPEX")["intention"].startswith("A compact APEX prototype")
    assert "later paragraph" not in board.state("MiniAPEX")["intention"]
    # Carrying twice does not open anything twice.
    again = carry_projects(board, tmp_path / "WARP")
    assert again["opened"] == [] and sorted(again["already"]) == ["MiniAPEX", "Unreadable"]


def test_carrying_from_somewhere_with_no_projects_says_so(tmp_path):
    from warp2.store.carry import carry_projects
    from warp2.store.projects import Projects
    from warp2.store.store import Store
    root = tmp_path / "tree"
    root.mkdir()
    store = Store(tmp_path / "state", run="carry", view_path=tmp_path / "v.sqlite3")
    report = carry_projects(Projects(store, root), tmp_path / "nowhere")
    assert report["opened"] == []
    assert "no projects folder" in report["skipped"][0]["why"]


def test_what_is_still_to_be_built_is_read_from_a_sentence(tmp_path):
    """READ FROM WHAT HE ALREADY WROTE, NOT INVENTED.

    Intention: BEHEMOTH_EYE's architecture document ends with a sentence naming
    seven things still to be built. Those are stated intentions in Andrew's own
    words, and reading them is a carry. Inventing seven of them would be WARP's
    198,047 model-written tags all over again — which is why this returns
    candidates and writes nothing.
    """
    from warp2.store.carry import read_unbuilt
    doc = tmp_path / "arch.md"
    doc.write_text(
        "## Current implementation boundary\n\n"
        "Live artifacts: quite a lot of things that are done.\n\n"
        "Still to be built and independently proven: a pair with a real depth\n"
        "dimension, action pair families and the authorization policy behind\n"
        "them, the maintenance cycle, and native model replacement.\n\n"
        "The substrate is deliberately not wired in.\n", encoding="utf-8")
    found = read_unbuilt(doc)
    assert [row["intention"] for row in found] == [
        "a pair with a real depth dimension",
        "action pair families and the authorization policy behind them",
        "the maintenance cycle",
        "native model replacement"]
    # The name is a handle; the whole sentence stays as the intention, because
    # the intention is what the gate checks an artifact against.
    assert found[0]["name"] == "pair real depth dimension"


def test_a_bullet_list_of_what_is_missing_is_read_too(tmp_path):
    from warp2.store.carry import read_unbuilt
    doc = tmp_path / "plan.md"
    doc.write_text(
        "# Plan\n\nStill to do:\n"
        "- hold the shrink guard at one\n"
        "- convert arbitrary modalities into fixed representations\n\n"
        "Something else entirely.\n", encoding="utf-8")
    found = read_unbuilt(doc)
    assert [row["intention"] for row in found] == [
        "hold the shrink guard at one",
        "convert arbitrary modalities into fixed representations"]


def test_a_document_that_says_nothing_is_missing_proposes_nothing(tmp_path):
    """Intention: deliberately narrow. A general parser for "what is missing"
    would be a machine for inventing work, which is the failure this whole tree
    is a reaction to."""
    from warp2.store.carry import read_unbuilt
    doc = tmp_path / "readme.md"
    doc.write_text("# A document\n\nIt describes something finished.\n", encoding="utf-8")
    assert read_unbuilt(doc) == []
    assert read_unbuilt(tmp_path / "not-here.md") == []


def test_a_files_header_does_not_speak_for_the_area_it_realises(tmp_path):
    """DEFECT 37 — TWO WRITERS ON ONE SUBJECT'S INTENTION.

    Intention: `add_area` states `user_intention` about the ARTIFACT on
    purpose, because that is the subject the gate's `realizes_the_intention`
    clause reads. This carry states the same attribute about the same file from
    its own header, and every area artifact in this tree has one — so running
    the carry after opening a project replaced what the work is checked against
    with what the file already says about itself. A check that circular passes
    for the wrong reason.
    """
    from warp2.store.projects import Projects

    root = tmp_path / "src"
    (root / "projects" / "thing").mkdir(parents=True)
    store = _store(tmp_path)
    projects = Projects(store, root)
    projects.open("Thing", intention="a thing")
    made = projects.add_area("Thing", "The Part", "hold the number at ten")
    artifact = root / made["artifact"]
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text("#  User intention:\n#    whatever this file says\n", encoding="utf-8")

    report = carry_header_intentions(store, root)
    assert report["already_stated"] == 1
    assert store.current(subject=made["artifact"],
                         attr="user_intention")[0]["value"] == "hold the number at ten"


def test_but_a_file_that_is_nobodys_artifact_still_gets_its_header_read(tmp_path):
    """Intention: the narrow test is `for_area`, not "has an intention already",
    so the carry keeps doing the job it exists for — including correcting its
    own earlier reading, which the test above this one requires."""
    root = tmp_path / "src"
    root.mkdir()
    (root / "loose.py").write_text("#  User intention:\n#    what this file is for\n",
                                   encoding="utf-8")
    store = _store(tmp_path)
    report = carry_header_intentions(store, root)
    assert report["stated"] == 1 and report["already_stated"] == 0
    assert store.current(subject="loose.py",
                         attr="user_intention")[0]["value"] == "what this file is for"
