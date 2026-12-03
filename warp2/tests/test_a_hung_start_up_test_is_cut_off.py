# WARP3/warp2/tests/test_a_hung_start_up_test_is_cut_off.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_a_hung_start_up_test_is_cut_off.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : run_tests.py (main, PREFLIGHT_TESTS, TEST_LIMIT_SECONDS).
#  Description:
#    BUILD_LOG 661. A start-up test that hangs used to hold the warp's start
#    for ever. Now, in the start-up tests only, a test quiet past its limit is
#    cut off, named, and counted as failed, so the gate ends.
#  User intention (Andrew, 2026-10-16): the builder keeps the warp in working
#    order and restarts it when something went wrong; a start that never ends
#    keeps the warp down with nobody told why.
# ============================================================================
from __future__ import annotations

import shutil
import threading
from pathlib import Path

import run_tests

HUNG = '''
import time


def test_hangs():
    """Intention: stands in for a start-up test that never ends."""
    time.sleep(120)
'''


def test_a_hung_start_up_test_is_cut_off_and_named(tmp_path, monkeypatch):
    """Intention: the gate ends within seconds, fails, and names the hung test."""
    shutil.copy(Path(run_tests.__file__), tmp_path / "run_tests.py")
    (tmp_path / "test_hung.py").write_text(HUNG, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_tests, "PREFLIGHT_TESTS", ("test_hung.py",))
    monkeypatch.setattr(run_tests, "TEST_LIMIT_SECONDS", 3.0)
    result = {}
    worker = threading.Thread(target=lambda: result.setdefault("code", run_tests.main(preflight=True)), daemon=True)
    worker.start()
    worker.join(60)
    assert not worker.is_alive(), "the hung start-up test was not cut off"
    assert result["code"] != 0
    out = (tmp_path / "state" / "diagnostics" / "tests.out.txt").read_text(encoding="utf-8")
    assert "CUT OFF" in out and "test_hung.py::test_hangs" in out
    assert "1 FAILED" in out and "ALL TESTS PASSED" not in out


def test_the_full_run_has_no_cut_off():
    """Intention: only the start-up gate cuts; the long full run still only warns."""
    watch = run_tests.Watch(print)
    assert watch.limit == 0.0
