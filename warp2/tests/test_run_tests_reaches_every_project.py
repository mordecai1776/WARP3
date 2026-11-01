# WARP2/warp2/tests/test_run_tests_reaches_every_project.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tests/test_run_tests_reaches_every_project.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : run_tests.py (roots, command_for).
#  Description:
#    Fix 7.4 (check H3). RUN_TESTS.bat runs the project tests too — about 130
#    test files under projects/ never ran, the reader and dead-node fixes'
#    tests among them. Each folder runs as its own pytest, one after another,
#    so two projects' `tests` packages never clash, with one running score.
#  User intention (Andrew, 2026-09-24): "who builds tests with no visual
#    cues" — every test shown as it runs.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import run_tests

ROOT = Path(__file__).resolve().parents[2]


def test_every_project_with_tests_is_a_root(tmp_path):
    """Intention: warp2 first, then each project folder that holds a test, in name order; archives left out."""
    for rel in ("warp2/tests/test_a.py", "projects/b/tests/test_b.py", "projects/a/test_a.py",
                "projects/c/main.py", "projects/d/archive/test_old.py"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    assert run_tests.roots(tmp_path) == ["warp2", "projects/a", "projects/b"]


def test_the_real_tree_runs_the_eye_and_the_pictures_tests():
    """Intention: the two projects the warp runs every day are in the run."""
    roots = run_tests.roots(ROOT)
    assert roots[0] == "warp2"
    assert {"projects/behemoth_eye", "projects/centering_image"} <= set(roots)


def test_each_root_is_its_own_pytest():
    """Intention: one child per root, so a project's own `tests` package is collected on its own."""
    command = run_tests.command_for("projects/behemoth_eye")
    assert command[-1] == "projects/behemoth_eye" and "pytest" in command


def test_every_project_src_folder_is_on_the_path(tmp_path):
    """Intention: a project that keeps its package in src/ (uhe, miniapex)
    is importable in the run, and so is a sibling it needs (uhe needs the
    adaptive layers), as each project's own launcher arranges."""
    for rel in ("projects/a/src/a/__init__.py", "projects/b/main.py", "projects/c/src/c/__init__.py"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    assert run_tests.src_paths(tmp_path) == ["projects/a/src", "projects/c/src"]
    command = run_tests.command_for("projects/a", paths=run_tests.src_paths(tmp_path))
    at = command.index("pythonpath=. projects/a/src projects/c/src")
    assert command[at - 1] == "-o"


def test_retired_and_archived_tests_are_not_collected():
    """Intention: old code set aside in `_retired_*` or `archive` folders was
    collected and failed; it is kept, never run."""
    import subprocess
    import sys
    said = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider",
                           "projects/uhe", "projects/miniapex"], cwd=ROOT, capture_output=True, text=True,
                          timeout=300)
    assert "_retired" not in said.stdout and "/archive/" not in said.stdout, said.stdout[-2000:]
