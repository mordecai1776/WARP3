# WARP3/warp2/projects/tests/test_acting.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/projects/tests/test_acting.py
#  Used by   : pytest.
#  Uses      : warp2/projects/acting.py, warp2/record/pathway.py,
#              warp2/projects/runs.py, warp2/store/store.py.
#  Description:
#    Tests for ProjectHand: proves that a project acts through the single
#    pathway with automatic project/run attribution, and records standing
#    durable facts into the store.
#  User intention (Andrew, 2026-09-07):
#    "The project-side half: a project's actions through the one pathway...
#    act is Pathway.act with the project and the run already attached as context."
# ============================================================================
from pathlib import Path
import pytest

from warp2.projects.acting import ProjectHand
from warp2.projects.runs import Runs, subject_of
from warp2.record.pathway import Pathway
from warp2.store.store import Store


@pytest.fixture
def environment(tmp_path: Path):
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir()
    state.mkdir()
    # Intention: the STATE folder. This used to say `state / "facts.db"`,
    # which is a third spelling of where the store lives and is exactly the
    # mistake `store_home` exists to end.
    store = Store(state)
    pathway = Pathway(root, state, run_id="test_run_harness")
    runs = Runs(store)
    return root, state, store, pathway, runs


def _sample_stage():
    return {"samples": 5}


def test_project_hand_act_injects_project_and_run(environment):
    root, state, store, pathway, runs = environment
    hand = ProjectHand(project="centering_image", run="run_123", pathway=pathway, runs=runs)

    result = hand.act("generating", _sample_stage, isolate=False)
    assert result["outcome"] == "ok"
    assert result["value"] == {"samples": 5}

    # Verify journal entry carries project and run_id
    entries = list(pathway.journal.entries())
    generating_entries = [e for e in entries if e.get("verb") == "generating"]
    assert len(generating_entries) == 1
    entry = generating_entries[0]
    assert entry.get("project") == "centering_image"
    assert entry.get("run_id") == "run_123"
    assert entry.get("target") == "centering_image:generating"


def test_project_hand_note_records_durable_facts(environment):
    root, state, store, pathway, runs = environment
    hand = ProjectHand(project="centering_image", run="run_123", pathway=pathway, runs=runs)

    res = hand.note({"status": "running", "attempts": 15, "measured": {"acceptance": 0.85}})
    assert res["run"] == subject_of("centering_image", "run_123")

    # Verify facts were asserted in store
    facts = store.current(subject=subject_of("centering_image", "run_123"))
    attr_map = {f["attr"]: f["value"] for f in facts if f["attr"]}
    assert attr_map["status"] == "running"
    assert attr_map["attempts"] == "15"
    assert attr_map["measured_acceptance"] == "0.85"
