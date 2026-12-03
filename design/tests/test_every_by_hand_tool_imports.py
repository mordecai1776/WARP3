# WARP3/design/tests/test_every_by_hand_tool_imports.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_every_by_hand_tool_imports.py
#  Used by   : CHECK_FIXES.bat (every worker).
#  Uses      : (stdlib) re, subprocess, sys, pathlib; pytest. Each tool under projects/**/tools/ that Andrew or a
#              builder runs by hand (it has a __main__ block).
#  Description:
#    Every by-hand tool imports cleanly when Python is started isolated (-I: no PYTHONPATH, no current folder)
#    from a fresh empty folder - the way a .bat or a builder starts it from anywhere. The tool is loaded with
#    runpy under a name that is not __main__, so its work is never run; only its imports and its own search
#    path lines are tried. A missing package of the WARP's own (warp2, projects, a project's package) fails the
#    case; a package from outside that this Python does not have (torch in the VM, tomllib before 3.11) skips
#    that one case and says which, so the check is never passed off as run where it was not.
#    The case that started it is kept as an explicit counterexample: the 2285 snapshot of recreate_pictures.py
#    pointed its "WARP3" path line at projects and could not find warp2 (Codex 2286). It must keep failing here.
#  User intention (Andrew, 2026-11-07 04:01): "set the automation for Claude to look for errors like these and
#    other common errors that are being made within the construction of the warp ... make sure that all of the
#    automations follow that." (BUILD_LOG 2288; Codex 632 asked for this standing check.)
# ============================================================================
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
COUNTEREXAMPLE = ROOT / "archive/2026-11-26_recreation_start_gate_faults/recreate_pictures.peer2285.py"
LOADER = "import runpy,sys; runpy.run_path(sys.argv[1], run_name='by_hand_import_check')"
MISSING = re.compile(r"ModuleNotFoundError: No module named '([^'.]+)")


def by_hand_tools() -> list:
    """Intention: every tool file under projects/**/tools/ with a __main__ block, outside archives and caches."""
    found = []
    for path in sorted((ROOT / "projects").rglob("tools/*.py")):
        parts = set(path.relative_to(ROOT).parts)
        if "archive" in parts or "__pycache__" in parts or path.name.startswith("_counterexample_"):
            continue
        if "__main__" in path.read_text(encoding="utf-8", errors="replace"):
            found.append(path)
    return found


class OwnNames:
    """The top-level names that belong to the WARP itself: a folder or .py file at the root, in projects/, or one
    level inside a project. Intention: a missing one of these is the fault this check is for."""

    def __init__(self, root: Path) -> None:
        """Intention: the names read from the tree once."""
        places = [root, root / "projects", *[p for p in (root / "projects").iterdir() if p.is_dir()]]
        self.names = {p.stem for place in places for p in place.iterdir()
                      if p.is_dir() or p.suffix == ".py"}

    def holds(self, name: str) -> bool:
        """Intention: True when `name` is the WARP's own package."""
        return name in self.names


def import_alone(tool: Path, folder: Path) -> subprocess.CompletedProcess:
    """Intention: the tool loaded (not run) by an isolated Python started in an empty folder; its whole answer."""
    return subprocess.run([sys.executable, "-I", "-c", LOADER, str(tool)], cwd=str(folder),
                          capture_output=True, text=True, timeout=300)


def missing_name(said: str) -> str:
    """Intention: the top-level module named in the last ModuleNotFoundError, or "" when there is none."""
    names = MISSING.findall(said)
    return names[-1] if names else ""


def outside_package_missing(done: subprocess.CompletedProcess) -> str:
    """Intention: the name of a package from outside the WARP that stopped the import, or "" when the stop (if
    any) is the WARP's own - so a skip is only ever for a package this Python does not have."""
    name = missing_name(done.stderr) if done.returncode else ""
    return name if name and not OwnNames(ROOT).holds(name) else ""


@pytest.mark.parametrize("tool", by_hand_tools(), ids=lambda p: str(p.relative_to(ROOT)))
def test_a_by_hand_tool_imports_from_anywhere(tool, tmp_path):
    """Intention: the tool's imports and path lines hold when started isolated from an unrelated folder."""
    done = import_alone(tool, tmp_path)
    outside = outside_package_missing(done)
    if outside:
        pytest.skip(f"{outside} is not installed in this Python ({sys.version.split()[0]}); not tried here")
    assert done.returncode == 0, f"{tool.name} does not import from outside the checkout:\n{done.stderr[-3000:]}"


def test_the_tools_are_found():
    """Intention: the sweep sees the tools it is for, so an empty list can never pass for a clean one."""
    names = {p.name for p in by_hand_tools()}
    assert "recreate_pictures.py" in names, names


def test_the_2285_path_line_is_still_caught(tmp_path):
    """Intention: the kept counterexample (a 'WARP3' path line that pointed at projects) fails here - its copy is
    run from the tool's own folder so its path lines mean what they meant there."""
    if not COUNTEREXAMPLE.exists():
        pytest.fail(f"the counterexample is gone: {COUNTEREXAMPLE}")
    first = outside_package_missing(import_alone(COUNTEREXAMPLE, tmp_path))
    if first:
        pytest.skip(f"{first} is not installed in this Python; the counterexample is not tried here")
    copy = ROOT / "projects/behemoth_eye/eye/tools" / f"_counterexample_2285_{tmp_path.name}.py"
    copy.write_bytes(COUNTEREXAMPLE.read_bytes())
    try:
        done = import_alone(copy, tmp_path)
    finally:
        copy.unlink()
    assert done.returncode != 0 and OwnNames(ROOT).holds(missing_name(done.stderr)), done.stderr[-2000:]
