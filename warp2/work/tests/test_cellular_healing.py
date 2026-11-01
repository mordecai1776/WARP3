# WARP2/warp2/work/tests/test_cellular_healing.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_cellular_healing.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py, warp2/record/sandbox.py.
#  Description:
#    Tests for Cellular Self-Healing Reconstitution inside Loop:
#    - Passing proofs record the Last Known Good (LKG) digest for artifact & test.
#    - Failing revisions automatically restore the artifact to its proven LKG.
#    - Failing draft tests without prior LKG are removed to prevent tree pollution.
#  User intention (Andrew):
#    A tree that heals itself is only safe if the healing is measured. These
#    hold the three moments: a pass records what is now known good, a failing
#    revision goes back to it, and a draft that never passed is taken away
#    rather than left behind.
# ============================================================================
from __future__ import annotations

from pathlib import Path
import pytest

from warp2.work.loop import Loop
from warp2.util import sha256_hex


def _setup_tree(tmp_path):
    root = tmp_path / "tree"
    proj = root / "projects" / "myproj"
    proj.mkdir(parents=True)
    tests = proj / "tests"
    tests.mkdir(parents=True)
    
    (proj / "__init__.py").write_text("", encoding="utf-8")
    (tests / "__init__.py").write_text("", encoding="utf-8")
    
    artifact = proj / "math_ops.py"
    artifact.write_text(
        "def add(a, b):\n"
        "    return a + b\n",
        encoding="utf-8"
    )
    
    test_file = tests / "test_math_ops.py"
    test_file.write_text(
        "from projects.myproj.math_ops import add\n"
        "def test_add():\n"
        "    assert add(2, 3) == 5\n",
        encoding="utf-8"
    )
    return root


def _make_loop(tmp_path):
    root = _setup_tree(tmp_path)
    state = tmp_path / "state"
    machine = Loop(root, state, run_id="healing_test")
    return machine, root


def test_prove_records_lkg_on_pass(tmp_path):
    machine, root = _make_loop(tmp_path)
    
    art_rel = "projects/myproj/math_ops.py"
    test_rel = "projects/myproj/tests/test_math_ops.py"
    
    item = {
        "item": f"work:test:{art_rel}",
        "kind": "test",
        "target": art_rel,
    }
    done = {
        "outcome": "ok",
        "value": {
            "test": test_rel,
            "files": {test_rel: (root / test_rel).read_text(encoding="utf-8")}
        }
    }
    wrote = [{"path": test_rel, "outcome": "ok"}]
    
    proved = machine.prove(item, done, wrote=wrote)
    assert proved.get("passed") is True, f"proof did not pass: {proved}"
    
    # Verify LKG is recorded for both artifact and test
    art_sha = sha256_hex((root / art_rel).read_bytes())
    test_sha = sha256_hex((root / test_rel).read_bytes())
    
    assert machine.reconstitution.get_lkg(art_rel) == art_sha
    assert machine.reconstitution.get_lkg(test_rel) == test_sha


def test_prove_reconstitutes_lkg_on_failing_revise(tmp_path):
    machine, root = _make_loop(tmp_path)
    
    art_rel = "projects/myproj/math_ops.py"
    test_rel = "projects/myproj/tests/test_math_ops.py"
    
    # Establish LKG first
    good_sha = sha256_hex((root / art_rel).read_bytes())
    machine.reconstitution.record_lkg(art_rel, good_sha)
    machine.store.assert_fact(art_rel, "has", attr="verified_by", value=test_rel)
    
    # Now simulate a revise that breaks the function
    broken_code = (
        "def add(a, b):\n"
        "    return a - b  # deliberate bug\n"
    )
    # Write broken code via writes
    machine.writes.write(art_rel, broken_code, kind="revise")
    assert "return a - b" in (root / art_rel).read_text(encoding="utf-8")
    
    item = {
        "item": f"work:revise:{art_rel}",
        "kind": "revise",
        "target": art_rel,
    }
    done = {
        "outcome": "ok",
        "value": {
            "test": test_rel,
            "files": {art_rel: broken_code}
        }
    }
    wrote = [{"path": art_rel, "outcome": "ok"}]
    
    proved = machine.prove(item, done, wrote=wrote)
    assert proved.get("passed") is False
    
    # Reconstitution must have restored the file to its LKG
    restored_code = (root / art_rel).read_text(encoding="utf-8")
    assert "return a + b" in restored_code, "file was not restored to LKG"
    assert "return a - b" not in restored_code
    assert sha256_hex((root / art_rel).read_bytes()) == good_sha
    
    # Failure representation was compressed and saved
    tb_facts = machine.store.current(subject=art_rel, attr="last_traceback")
    assert tb_facts, "last_traceback was not saved"
    assert "AssertionError" in tb_facts[0]["value"]


def test_prove_removes_unproven_draft_test_on_failure(tmp_path):
    machine, root = _make_loop(tmp_path)
    
    art_rel = "projects/myproj/math_ops.py"
    failing_test_rel = "projects/myproj/tests/test_failing_draft.py"
    
    failing_test_code = (
        "from projects.myproj.math_ops import add\n"
        "def test_impossible():\n"
        "    assert add(1, 1) == 999\n"
    )
    machine.writes.write(failing_test_rel, failing_test_code, kind="test")
    assert (root / failing_test_rel).is_file()
    
    item = {
        "item": f"work:test:{art_rel}",
        "kind": "test",
        "target": art_rel,
    }
    done = {
        "outcome": "ok",
        "value": {
            "test": failing_test_rel,
            "files": {failing_test_rel: failing_test_code}
        }
    }
    wrote = [{"path": failing_test_rel, "outcome": "ok"}]
    
    proved = machine.prove(item, done, wrote=wrote)
    assert proved.get("passed") is False
    
    # The failing unproven test must be removed by reconstitution
    assert not (root / failing_test_rel).exists(), "unproven failing test was not removed from live tree"


def test_a_failing_candidate_never_reaches_the_live_tree(tmp_path):
    """Intention: THE POINT OF THE SHADOW. A revision that does not pass is
    proven in a copy of the project and discarded there, so the live file is
    the one that was always there — not a broken one that was written and then
    put back."""
    machine, root = _make_loop(tmp_path)
    art_rel = "projects/myproj/math_ops.py"
    test_rel = "projects/myproj/tests/test_math_ops.py"
    good = (root / art_rel).read_text(encoding="utf-8")

    item = {"item": f"work:revise:{art_rel}", "kind": "revise", "target": art_rel}
    done = {"outcome": "ok", "value": {
        "test": test_rel,
        "files": {art_rel: "def add(a, b):\n    return a - b  # deliberate bug\n"}}}

    shadow = machine.prove_in_shadow(item, done)
    assert shadow.get("attempted") is True, f"the shadow never ran: {shadow}"
    assert shadow.get("passed") is False, shadow
    assert (root / art_rel).read_text(encoding="utf-8") == good, \
        "the broken candidate reached the live tree"


def test_a_passing_candidate_is_proven_in_the_shadow_too(tmp_path):
    """Intention: the shadow is the proof, not a rehearsal — a good candidate
    passes there, so nothing has to run the same test twice."""
    machine, root = _make_loop(tmp_path)
    art_rel = "projects/myproj/math_ops.py"
    test_rel = "projects/myproj/tests/test_math_ops.py"

    item = {"item": f"work:revise:{art_rel}", "kind": "revise", "target": art_rel}
    done = {"outcome": "ok", "value": {
        "test": test_rel,
        "files": {art_rel: "def add(a, b):\n    return b + a\n"}}}

    shadow = machine.prove_in_shadow(item, done)
    assert shadow.get("attempted") is True
    assert shadow.get("passed") is True, shadow
    # The live file is still the old one: the shadow proves, the gateway writes.
    assert "return b + a" not in (root / art_rel).read_text(encoding="utf-8")


def test_a_blocked_candidate_does_not_delete_the_artifact(tmp_path):
    """Intention: THE DEFECT THE ORDER CHANGE COULD HAVE CREATED. Restoring to
    Last Known Good with no LKG recorded REMOVES the file. That was right when
    the failing bytes had just been written; with the shadow refusing the write
    it would delete a good artifact because a candidate for it failed elsewhere."""
    machine, root = _make_loop(tmp_path)
    art_rel = "projects/myproj/math_ops.py"
    test_rel = "projects/myproj/tests/test_math_ops.py"
    assert machine.reconstitution.get_lkg(art_rel) == "", "this test needs no LKG on record"

    item = {"item": f"work:revise:{art_rel}", "kind": "revise", "target": art_rel}
    done = {"outcome": "ok", "value": {
        "test": test_rel,
        "files": {art_rel: "def add(a, b):\n    return a - b\n"}}}

    shadow = machine.prove_in_shadow(item, done)
    proved = machine.prove(item, done, wrote=[], shadow=shadow)
    assert proved.get("passed") is False
    assert proved["reconstituted"]["outcome"] == "unchanged"
    assert (root / art_rel).is_file(), "a good artifact was deleted"
    assert "return a + b" in (root / art_rel).read_text(encoding="utf-8")


def test_the_shadow_mirrors_code_and_not_a_projects_state(tmp_path):
    """Intention: `projects/centering_image/` holds a 42 GB run under `state/`.
    A shadow that copied it would cost more than the work it is proving, and
    the rule that stops it is a property of imports rather than a list."""
    from warp2.record.sandbox import Sandbox
    machine, root = _make_loop(tmp_path)
    heavy = root / "projects" / "myproj" / "state" / "run1"
    heavy.mkdir(parents=True)
    (heavy / "block.json").write_bytes(b"x" * 2048)
    (root / "projects" / "myproj" / "docs").mkdir()
    (root / "projects" / "myproj" / "docs" / "NOTES.md").write_text("notes", encoding="utf-8")

    with Sandbox(root, cell_id="mirror_check") as shadow:
        mirrored = shadow.stage_project("projects/myproj")
        assert any(m.endswith("math_ops.py") for m in mirrored)
        assert any(m.endswith("test_math_ops.py") for m in mirrored)
        assert not (shadow.root / "projects" / "myproj" / "state").exists()
        assert not (shadow.root / "projects" / "myproj" / "docs").exists()


def test_prove_asserts_verified_by_when_test_passes_in_shadow(tmp_path):
    """Intention: when a test unit passes in the shadow sandbox, the artifact
    must be marked as verified_by the test in the facts store so truth.settle
    can close the work unit."""
    machine, root = _make_loop(tmp_path)
    art_rel = "projects/myproj/math_ops.py"
    test_rel = "projects/myproj/tests/test_math_ops.py"
    item = {"item": f"work:test:{art_rel}", "kind": "test", "target": art_rel}
    done = {"outcome": "ok", "value": {
        "test": test_rel,
        "files": {test_rel: (root / test_rel).read_text(encoding="utf-8")}}}
    shadow = {"attempted": True, "passed": True}
    wrote = [{"path": test_rel, "outcome": "ok"}]
    proved = machine.prove(item, done, wrote=wrote, shadow=shadow)
    assert proved.get("passed") is True
    facts = machine.store.current(subject=art_rel, attr="verified_by")
    assert facts and facts[0]["value"] == test_rel

