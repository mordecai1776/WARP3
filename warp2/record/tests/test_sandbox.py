# WARP3/warp2/record/tests/test_sandbox.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_sandbox.py
#  Used by   : pytest.
#  Uses      : warp2/record/sandbox.py, warp2/record/writes.py, warp2/store/store.py,
#              warp2/gate/proof.py.
#  Description:
#    Verify Shadow Sandboxes isolate candidate changes from the live tree,
#    and Reconstitution recovers components to their Last Known Good (LKG)
#    working digest on failure.
#  User intention (Andrew):
#    A sandbox that leaks into the live tree is worse than none, because it is
#    trusted. These hold the two claims the sandbox makes: nothing staged
#    reaches the tree until it is promoted, and a component that fails goes
#    back to its Last Known Good rather than being left broken.
# ============================================================================
from __future__ import annotations

import os
from pathlib import Path

from warp2.record.sandbox import Reconstitution, Sandbox
from warp2.record.writes import Writes
from warp2.store.store import Store


def _setup(tmp_path):
    root = tmp_path / "workspace"
    (root / "projects" / "uhe").mkdir(parents=True)
    state = tmp_path / "state"
    runtime = tmp_path / "runtime"
    os.environ["WARP3_RUNTIME_DIR"] = str(runtime)

    permits = lambda kind, rel: ""
    writes = Writes(root, state / "writes", permits=permits)
    store = Store(state / "store", view_path=tmp_path / "view.sqlite3")
    return root, writes, store


def test_sandbox_stages_without_polluting_live_tree(tmp_path):
    root, writes, store = _setup(tmp_path)
    live_target = root / "projects" / "uhe" / "core.py"
    assert not live_target.exists()

    with Sandbox(root, cell_id="cell_01") as sb:
        sb.stage("projects/uhe/core.py", "def compute(): return 42\n")
        # Sandbox has the staged file
        assert (sb.root / "projects" / "uhe" / "core.py").exists()
        # Live tree MUST NOT have the file yet
        assert not live_target.exists()

    # After exiting, sandbox is cleaned up
    assert not sb.root.exists()
    assert not live_target.exists()


def test_project_without_root_python_mirrors_namespace_packages(tmp_path):
    """Intention: src layouts and namespace parents must survive staged proof."""
    root, writes, store = _setup(tmp_path)
    project = root / "projects" / "uhe"
    module = project / "src" / "namespace" / "package" / "core.py"
    module.parent.mkdir(parents=True)
    module.write_text("def value(): return 42\n", encoding="utf-8")
    test = project / "tests" / "test_core.py"
    test.parent.mkdir()
    test.write_text(
        "from namespace.package import core\n\n"
        "def test_value():\n    assert core.value() == 42\n", encoding="utf-8")
    state_code = project / "state" / "run" / "snapshot.py"
    state_code.parent.mkdir(parents=True)
    state_code.write_text("runtime_snapshot = True\n", encoding="utf-8")
    with Sandbox(root) as shadow:
        mirrored = shadow.stage_project("projects/uhe")
        relative = module.relative_to(root).as_posix()
        assert relative in mirrored
        assert (shadow.root / relative).read_bytes() == module.read_bytes()
        assert not (shadow.root / "projects/uhe/state").exists()
        from warp2.gate.proof import Proof
        result = Proof(store, root).check_sandboxed(
            relative, test.relative_to(root).as_posix(), shadow.root)
        assert result["passed"], result
    store.close()


def test_sandbox_promote_commits_to_live_tree(tmp_path):
    root, writes, store = _setup(tmp_path)
    live_target = root / "projects" / "uhe" / "core.py"

    with Sandbox(root, cell_id="cell_02") as sb:
        sb.stage("projects/uhe/core.py", "def compute(): return 100\n")
        results = sb.promote(writes, kind="build")
        assert len(results) == 1
        assert results[0]["outcome"] == "written"

    # Now the live tree has the file
    assert live_target.exists()
    assert live_target.read_text(encoding="utf-8") == "def compute(): return 100\n"


def test_reconstitution_restores_lkg_after_bad_modification(tmp_path):
    root, writes, store = _setup(tmp_path)
    recon = Reconstitution(store, writes)
    rel = "projects/uhe/core.py"

    # 1. Write initial good version and mark as LKG
    good_res = writes.write(rel, "def good(): return True\n", kind="build")
    good_sha = good_res["sha256"]
    recon.record_lkg(rel, good_sha)
    assert recon.get_lkg(rel) == good_sha

    # 2. Modify to broken version
    writes.write(rel, "def broken(): unclosed syntax", kind="revise")
    assert "broken" in (root / rel).read_text(encoding="utf-8")

    # 3. Reconstitute back to LKG
    res = recon.restore_lkg(rel, kind="revise")
    assert res["outcome"] == "written"
    assert (root / rel).read_text(encoding="utf-8") == "def good(): return True\n"


def test_reconstitution_removes_unproven_draft_if_no_lkg(tmp_path):
    root, writes, store = _setup(tmp_path)
    recon = Reconstitution(store, writes)
    rel = "projects/uhe/draft.py"

    # Write a new draft that was never proven (no LKG recorded)
    writes.write(rel, "def draft(): fail\n", kind="build")
    assert (root / rel).exists()

    # Reconstitution on unproven draft removes it to keep tree clean
    res = recon.restore_lkg(rel, kind="build")
    assert res["outcome"] == "removed"
    assert not (root / rel).exists()


def test_a_file_that_was_already_there_is_never_removed_as_a_failed_draft(tmp_path):
    """THE 16 DELETED TESTS.

    Intention: with no LKG recorded, this removed the live file on the
    assumption it was an unproven draft that had just failed. An LKG is only
    recorded when something PASSES — so a file that had never passed was
    deleted the first time any verification about it failed, however long it
    had stood and whoever had written it.

    MEASURED on Andrew's tree: 16 removals in the write ledger, every one a
    test file, every one with a `before` digest. On 2026-09-11 at 18:05:28 it
    deleted `projects/behemoth_eye/tests/test_concept_population.py`, last
    written 40 hours earlier by a different run, in a pass that had written
    nothing to that path at all.
    """
    root, writes, store = _setup(tmp_path)
    part = "projects/uhe/kept.py"

    writes.write(part, "def first(): return 1\n", kind="test")     # created here
    writes.write(part, "def second(): return 2\n", kind="test")    # replaced it

    keeper = Reconstitution(store, writes)
    said = keeper.restore_lkg(part, kind="test")

    assert said["outcome"] == "kept", said
    assert (root / part).is_file(), "a file that was already there was deleted"
    assert (root / part).read_text(encoding="utf-8") == "def second(): return 2\n"
    store.close()


def test_a_draft_this_attempt_created_is_still_taken_back(tmp_path):
    """Intention: the guard must not become a refusal to clean up. A file that
    did not exist until this wrote it IS a draft, and a draft that failed comes
    out of the tree exactly as before."""
    root, writes, store = _setup(tmp_path)
    part = "projects/uhe/draft.py"

    writes.write(part, "def only(): return 1\n", kind="test")

    keeper = Reconstitution(store, writes)
    said = keeper.restore_lkg(part, kind="test")

    assert said["outcome"] == "removed", said
    assert not (root / part).exists()
    store.close()


def test_a_proven_version_is_still_what_gets_put_back(tmp_path):
    """Intention: the guard sits after the LKG path and must not shadow it —
    when something proven is recorded, that is what the file goes back to."""
    root, writes, store = _setup(tmp_path)
    part = "projects/uhe/proven.py"

    good = writes.write(part, "def good(): return 1\n", kind="test")
    keeper = Reconstitution(store, writes)
    keeper.record_lkg(part, str(good["sha256"]))
    writes.write(part, "def broken(: \n", kind="test")

    said = keeper.restore_lkg(part, kind="test")
    assert said["outcome"] not in ("removed", "kept"), said
    assert (root / part).read_text(encoding="utf-8") == "def good(): return 1\n"
    store.close()
