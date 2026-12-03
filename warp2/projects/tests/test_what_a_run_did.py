# WARP3/warp2/projects/tests/test_what_a_run_did.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/projects/tests/test_what_a_run_did.py
#  Used by   : pytest.
#  Uses      : warp2/projects/runs.py, warp2/projects/ingest.py,
#              warp2/store/projects.py, warp2/store/store.py.
#  Description:
#    A project's runs held to four things: only what moved is stated, the run
#    keeps its history when it moves, what a run made is named by where it is
#    and what it hashes to rather than copied, and a snapshot that will not
#    parse is reported instead of swallowed.
#  User intention (Andrew, 2026-09-07):
#    "All actions made with them or on them are placed into the kg it should
#    also have there versions and history." Asked where the evidence should
#    live he chose SPLIT BY KIND — the claim into the record, the bytes left
#    where they are.
# ============================================================================
from __future__ import annotations

import json

from warp2.projects.ingest import Ingest
from warp2.projects.runs import Runs, subject_of
from warp2.store.projects import Projects
from warp2.store.store import Store


def _machine(tmp_path):
    root = tmp_path / "tree"
    (root / "projects").mkdir(parents=True)
    state = tmp_path / "state"
    store = Store(state / "store", run="runs", view_path=tmp_path / "view.sqlite3")
    projects = Projects(store, root)
    projects.open("CENTERING_IMAGE", intention="test centering training")
    runs = Runs(store)
    return store, projects, runs, Ingest(runs, projects, state), state


def _publish(state, run, payload):
    where = state / "centering_image" / run
    where.mkdir(parents=True, exist_ok=True)
    (where / "monitor.json").write_text(json.dumps(payload), encoding="utf-8")
    return where


SNAPSHOT = {"run_id": "run_A", "status": "running", "updated_at": "2026-09-07T02:35:21Z",
            "attempt": 25, "message": "moondream is reading the attempt.",
            "metrics": {"reader_acceptance": 0.15}}


def test_a_published_run_becomes_facts_the_project_contains(tmp_path):
    """Intention: on 2026-09-07 four runs of CENTERING_IMAGE had come and gone
    and `project:centering_image` held zero facts. A run is a subject the
    project CONTAINS, as a relation and not only as an attribute, because that
    is the edge a walk from the project follows."""
    store, projects, runs, ingest, state = _machine(tmp_path)
    _publish(state, "run_A", SNAPSHOT)
    report = ingest.take("CENTERING_IMAGE")
    assert report["read"] == 1
    held = [fact["object"] for fact
            in store.current(subject="project:centering_image", relation="contains")]
    assert subject_of("project:centering_image", "run_A") in held
    standing = runs.of("project:centering_image")[0]
    assert standing["status"] == "running"
    assert standing["measured"]["reader_acceptance"] == "0.15"


def test_only_what_moved_is_stated(tmp_path):
    """THE WRITE-IN-A-LOOP FAILURE, PREVENTED.

    Intention: this is read on every pass. Asserting an unchanged attribute is
    not free — the store ends the old fact and writes a new one — so a sampler
    that restated a run's status every pass would fill the fact lane with a run
    not changing.
    """
    store, projects, runs, ingest, state = _machine(tmp_path)
    _publish(state, "run_A", SNAPSHOT)
    ingest.take("CENTERING_IMAGE")
    before = len(store.current())
    assert ingest.take("CENTERING_IMAGE")["unchanged"] == 1
    assert len(store.current()) == before
    _publish(state, "run_A", dict(SNAPSHOT, attempt=26,
                                  updated_at="2026-09-07T02:36:00Z"))
    assert ingest.take("CENTERING_IMAGE")["read"] == 1
    assert runs.standing(subject_of("project:centering_image", "run_A"))["attempts"] == "26"


def test_a_run_that_ends_says_so_and_keeps_what_it_used_to_say(tmp_path):
    """Intention: a run that read `running` for thirteen hours after its last
    update, and one that died on WinError 5, were both invisible. The store
    ends the old attribute rather than editing it, so what the run said before
    it failed stays answerable — that is the history, and it needs no second
    mechanism."""
    store, projects, runs, ingest, state = _machine(tmp_path)
    _publish(state, "run_A", SNAPSHOT)
    ingest.take("CENTERING_IMAGE")
    _publish(state, "run_A", dict(SNAPSHOT, status="failed",
                                  updated_at="2026-09-07T14:52:02Z",
                                  message="Run failed: [WinError 5] Access is denied"))
    ingest.take("CENTERING_IMAGE")
    run = subject_of("project:centering_image", "run_A")
    now = runs.standing(run)
    assert now["status"] == "failed"
    assert now["ended"] == "2026-09-07T14:52:02Z"
    assert "WinError 5" in now["note"]
    said = [fact["value"] for fact in store.history(run) if fact["attr"] == "status"]
    assert said == ["running", "failed"]


def test_what_a_run_made_is_named_not_copied(tmp_path):
    """ANDREW'S SPLIT BY KIND, MECHANICALLY.

    Intention: the runs on disk weighed 426 MB and one run directory held 698
    files. The claim enters the record and the bytes do not — a thing a run
    made is stated by its path and what it hashes to, with `derives` pointing
    from the thing to the run that produced it.
    """
    store, projects, runs, ingest, state = _machine(tmp_path)
    where = _publish(state, "run_A", dict(SNAPSHOT, image="attempt_00098.png",
                                          checkpoint="checkpoint_00097"))
    (where / "attempt_00098.png").write_bytes(b"not really a png")
    (where / "checkpoint_00097").mkdir()
    (where / "checkpoint_00097" / "block.json").write_text("{}", encoding="utf-8")
    assert ingest.take("CENTERING_IMAGE")["artifacts"] == 2
    image = "state/centering_image/run_A/attempt_00098.png"
    made = [fact["object"] for fact in store.current(subject=image, relation="derives")]
    assert made == [subject_of("project:centering_image", "run_A")]
    assert store.current(subject=image, attr="made_digest")[0]["value"]
    folder = "state/centering_image/run_A/checkpoint_00097"
    assert store.current(subject=folder, attr="kind")[0]["value"] == "folder"


def test_a_snapshot_naming_a_path_outside_its_run_states_nothing(tmp_path):
    """Intention: a snapshot is written by a project, and a project must not be
    able to make the store state facts about anywhere else on the machine. The
    only paths taken are ones that resolve inside the run's own directory."""
    store, projects, runs, ingest, state = _machine(tmp_path)
    (state / "elsewhere.txt").write_text("not this", encoding="utf-8")
    _publish(state, "run_A", dict(SNAPSHOT, escape="../../elsewhere.txt"))
    assert ingest.take("CENTERING_IMAGE")["artifacts"] == 0
    assert not store.current(relation="derives")


def test_a_snapshot_that_will_not_parse_is_reported_and_read_again(tmp_path):
    """Intention: a half-written file is exactly how a crashed writer looks
    from here. It is named in the report rather than swallowed, and its digest
    is NOT remembered, so the next pass reads it again instead of treating a
    truncated write as the run's final word."""
    store, projects, runs, ingest, state = _machine(tmp_path)
    where = _publish(state, "run_A", SNAPSHOT)
    (where / "monitor.json").write_text('{"run_id": "run_A", "sta', encoding="utf-8")
    report = ingest.take("CENTERING_IMAGE")
    assert report["read"] == 0
    assert report["unreadable"] and report["unreadable"][0]["run"] == "run_A"
    assert ingest.take("CENTERING_IMAGE")["unchanged"] == 0


def test_every_project_is_read_in_one_call(tmp_path):
    """Intention: the loop takes ONE action for this, not one per project, and
    a project that publishes nothing costs a glob that finds nothing rather
    than being special-cased."""
    store, projects, runs, ingest, state = _machine(tmp_path)
    projects.open("MiniAPEX", intention="a compact prototype")
    _publish(state, "run_A", SNAPSHOT)
    report = ingest.sweep()
    assert report["projects"] == 2
    assert report["read"] == 1
    assert report["moved"] == ["CENTERING_IMAGE/run_A"]
