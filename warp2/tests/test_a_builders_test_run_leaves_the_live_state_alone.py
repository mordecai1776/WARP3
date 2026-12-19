# WARP3/warp2/tests/test_a_builders_test_run_leaves_the_live_state_alone.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_a_builders_test_run_leaves_the_live_state_alone.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : run_tests.py (as a pytest plugin, the way the start gate loads it), subprocess, pathlib.
#  Description:
#    A test run given WARP3_GATE_STATE writes its plain copy and its kept failures into that folder and never into
#    the state/ folder of the place it runs from (BUILD_LOG 3078). Seen 2026-12-19 06:54Z: a builder's --preflight
#    from the VM left the live tests.out.txt empty and a card mark in the live state/locks/card.
#  User intention (Andrew): keep everything - the start's own test receipt must not be written over by a builder.
# ============================================================================
import os
import subprocess
import sys
from pathlib import Path


def test_a_named_gate_state_takes_the_failures_and_the_live_state_gets_nothing(tmp_path):
    """Intention: with WARP3_GATE_STATE named, a failing test's kept report lands there, and the folder the run
    starts from gets no state/ at all. Fails on the old run_tests.py (it always wrote under ./state)."""
    root = Path(__file__).resolve().parents[2]
    live, scratch = tmp_path / "live", tmp_path / "scratch"
    live.mkdir()
    case = live / "test_case.py"
    case.write_text("def test_case():\n    assert False, 'kept where it was told'\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [str(root), os.environ.get("PYTHONPATH")])),
               WARP3_GATE_STATE=str(scratch))
    run = subprocess.run([sys.executable, "-m", "pytest", "-p", "run_tests", "-q", "-p", "no:cacheprovider",
                          str(case)], cwd=live, env=env, capture_output=True, text=True, timeout=60)
    assert run.returncode == 1, run.stdout + run.stderr
    kept = list((scratch / "diagnostics" / "test_failures").rglob("*.txt"))
    assert len(kept) == 1, run.stdout + run.stderr
    assert b"kept where it was told" in kept[0].read_bytes()
    assert not (live / "state").exists()


def test_with_no_name_the_run_still_writes_where_the_start_gate_reads():
    """Intention: unset, the plain copy is still state/diagnostics/tests.out.txt - the file the warp's start, its
    patience (warp2/control/preflight.py) and triage read."""
    root = Path(__file__).resolve().parents[2]
    env = {k: v for k, v in os.environ.items() if k != "WARP3_GATE_STATE"}
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(root), os.environ.get("PYTHONPATH")]))
    said = subprocess.run([sys.executable, "-c", "import run_tests; print(run_tests.OUT.as_posix())"],
                          cwd=root, env=env, capture_output=True, text=True, timeout=60)
    assert said.stdout.strip() == "state/diagnostics/tests.out.txt", said.stdout + said.stderr
