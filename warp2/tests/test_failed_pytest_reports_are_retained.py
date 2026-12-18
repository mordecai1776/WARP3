# WARP3/warp2/tests/test_failed_pytest_reports_are_retained.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_failed_pytest_reports_are_retained.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : run_tests.py pytest plugin, subprocess, pathlib.
#  Description:
#    a later passing run cannot replace a failed run's evidence.
#  User intention: keep failed-run evidence; Eye Relay codex-476.
# ============================================================================
import os
from pathlib import Path
import subprocess
import sys


def test_a_failed_runs_fingerprints_survive_a_passing_rerun(tmp_path):
    root = Path(__file__).resolve().parents[2]
    case = tmp_path / "test_case.py"
    case.write_text("def test_case():\n    assert False, {'before': [1, 7], 'after': [2, 7]}\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(root))
    command = [sys.executable, "-m", "pytest", "-p", "run_tests", "-q", str(case)]
    failed = subprocess.run(command, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
    assert failed.returncode == 1, failed.stdout + failed.stderr
    kept = list((tmp_path / "state/diagnostics/test_failures").rglob("*.txt"))
    assert len(kept) == 1, failed.stdout + failed.stderr
    original = kept[0].read_bytes()
    assert b"before" in original and b"after" in original and b"test_case" in original
    case.write_text("def test_case():\n    assert True\n", encoding="utf-8")
    passed = subprocess.run(command, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert kept[0].read_bytes() == original
    assert list((tmp_path / "state/diagnostics/test_failures").rglob("*.txt")) == kept
