# WARP3/warp2/tests/test_a_stack_dump_is_not_a_sign_of_life.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_a_stack_dump_is_not_a_sign_of_life.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : run_tests.py (main, Watch, dump_line, command_for,
#              PREFLIGHT_TESTS, TEST_LIMIT_SECONDS).
#  Description:
#    BUILD_LOG 1380. The start-up cut-off (BUILD_LOG 661) ends a test that has
#    been quiet past its limit. But pytest's own faulthandler prints a stack
#    dump when a test runs long, and those dump lines counted as "signs of
#    life", so the quiet clock started over and the cut never came. On
#    2026-11-07 a start-up run went 14+ minutes on one test this way. Now a
#    stack dump is not a sign of life; the cut comes on time.
#  User intention (Andrew, 2026-10-16): the builder keeps the warp in working
#    order; a start that never ends keeps the warp down with nobody told why.
# ============================================================================
from __future__ import annotations

import shutil
import threading
from pathlib import Path

import run_tests

DUMPING = '''
import faulthandler
import time


def test_hangs_while_dumping():
    """Intention: stands in for a hung start-up test whose stack is dumped every second."""
    faulthandler.dump_traceback_later(1, repeat=True)
    time.sleep(120)
'''


def test_a_hung_test_that_keeps_dumping_its_stack_is_still_cut_off(tmp_path, monkeypatch):
    """Intention: stack dumps every second do not keep a hung start-up test alive."""
    shutil.copy(Path(run_tests.__file__), tmp_path / "run_tests.py")
    (tmp_path / "test_dumping.py").write_text(DUMPING, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_tests, "PREFLIGHT_TESTS", ("test_dumping.py",))
    monkeypatch.setattr(run_tests, "TEST_LIMIT_SECONDS", 3.0)
    plain = run_tests.command_for

    def unhidden(*targets, paths=()):
        """Intention: let the test's own dumps reach the window, as pytest's faulthandler dumps do."""
        command = plain(*targets, paths=paths)
        command.insert(command.index("pytest") + 1, "-s")
        return command

    monkeypatch.setattr(run_tests, "command_for", unhidden)
    result = {}
    worker = threading.Thread(target=lambda: result.setdefault("code", run_tests.main(preflight=True)), daemon=True)
    worker.start()
    worker.join(60)
    assert not worker.is_alive(), "stack dumps kept the hung start-up test alive"
    out = (tmp_path / "state" / "diagnostics" / "tests.out.txt").read_text(encoding="utf-8")
    assert "CUT OFF" in out and "test_dumping.py::test_hangs_while_dumping" in out
    assert result["code"] != 0


def test_dump_lines_are_told_from_test_lines():
    """Intention: faulthandler's lines are not life; pytest's own lines are."""
    for line in ("Timeout (0:10:00)!", "Thread 0x00003f2c (most recent call first):",
                 "Current thread 0x00001a2b (most recent call first):",
                 '  File "C:\\\\x\\\\y.py", line 12 in f', "", "Thr"):
        assert run_tests.dump_line(line), line
    for line in ("warp2/x/tests/test_a.py::test_b PASSED [ 50%]", "collecting ... collected 3 items"):
        assert not run_tests.dump_line(line), line


def test_a_dump_line_does_not_reset_the_quiet_clock():
    """Intention: the Watch's clock moves only for real output."""
    watch = run_tests.Watch(print)
    watch.last = 0.0
    watch.heard('  File "C:\\\\x.py", line 3 in g')
    assert watch.last == 0.0
    watch.heard("warp2/x/tests/test_a.py::test_b PASSED")
    assert watch.last > 0.0


def test_a_pass_printed_after_a_stack_dump_is_counted(tmp_path, monkeypatch):
    """Pytest can print the test name and its result on opposite sides of a dump."""
    shutil.copy(Path(run_tests.__file__), tmp_path / "run_tests.py")
    (tmp_path / "test_slow.py").write_text(
        "import time\n\ndef test_slow_pass():\n    time.sleep(0.4)\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_tests, "PREFLIGHT_TESTS", ("test_slow.py",))
    command_for = run_tests.command_for

    def dump_early(*targets, paths=()):
        return [*command_for(*targets, paths=paths), "-o", "faulthandler_timeout=0.1"]

    monkeypatch.setattr(run_tests, "command_for", dump_early)
    code = run_tests.main(preflight=True)
    saved = run_tests.OUT.read_text(encoding="utf-8")
    assert "test_slow_pass Timeout" in saved
    assert any(line.startswith("PASSED ") and line.endswith("[100%]") for line in saved.splitlines())
    assert code == 0
    assert "1 passed, 0 failed, 0 skipped" in saved
