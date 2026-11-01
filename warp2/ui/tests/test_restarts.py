# WARP2/warp2/ui/tests/test_restarts.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/tests/test_restarts.py
#  Used by   : pytest.
#  Uses      : warp2/ui/restarts.py (CrashPause, ExitNote), warp2/ui/runner.py.
#  Description:
#    The GUI runner starts the loop again after a crash, waits longer only
#    while the crash keeps coming back quickly, ends on exit 0 as before, and
#    never lets a pause delay ALL_STOP.
#  User intention (Andrew, 2026-09-23):
#    "fix why it didnt restart itself."
# ============================================================================
from __future__ import annotations

import json
import subprocess

from warp2.ui import runner as runner_mod
from warp2.ui.restarts import FIRST_PAUSE, CrashPause, ExitNote


def test_a_clean_reload_restarts_at_once():
    """Intention: exit 3 is the reload boundary, and nothing waits for it."""
    assert CrashPause().after(3, 0.5) == 0.0


def test_quick_crashes_double_the_pause_and_a_long_run_forgives():
    """Intention: a crash loop cannot spin the machine; one real run resets it."""
    pause = CrashPause()
    first = pause.after(1, 0.2)
    second = pause.after(1, 0.2)
    assert second == first * 2
    assert pause.after(1, 10_000.0) == FIRST_PAUSE


def test_the_exit_is_written_down(tmp_path):
    """Intention: a crash leaves a line a person can find."""
    row = ExitNote(tmp_path).write(1, 42.0, 2.0)
    lines = (tmp_path / "diagnostics" / "runner_exits.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[-1])["returncode"] == 1 and row["restart_in"] == 2.0


class _Ran:
    """Intention: a finished child with a chosen exit code."""

    def __init__(self, code: int) -> None:
        self.returncode = code


def _fake_runs(monkeypatch, codes):
    """Intention: subprocess.run hands back these codes in order and counts calls."""
    calls = []

    def fake(*args, **kwargs):
        calls.append(args)
        return _Ran(codes[len(calls) - 1])
    monkeypatch.setattr(subprocess, "run", fake)
    monkeypatch.setattr(runner_mod, "wait_unless_halted", lambda state, seconds: False)
    # Intention: the prestart gate passes here; these tests are about the
    # crash loop, and the gate has its own (warp2/control/tests/test_preflight.py).
    monkeypatch.setattr("warp2.control.preflight.passes", lambda root: True)
    return calls


def test_a_crash_is_restarted_and_zero_ends_it(tmp_path, monkeypatch):
    """THE DEFECT. A crash used to be returned as the runner's own exit."""
    calls = _fake_runs(monkeypatch, [1, 3, 0])
    assert runner_mod.main([str(tmp_path), str(tmp_path / "state")]) == 0
    assert len(calls) == 3


def test_a_stop_during_the_pause_ends_it(tmp_path, monkeypatch):
    """Intention: ALL_STOP is never delayed by a crash pause."""
    calls = _fake_runs(monkeypatch, [1, 1, 1])
    monkeypatch.setattr(runner_mod, "wait_unless_halted", lambda state, seconds: True)
    assert runner_mod.main([str(tmp_path), str(tmp_path / "state")]) == 0
    assert len(calls) == 1
