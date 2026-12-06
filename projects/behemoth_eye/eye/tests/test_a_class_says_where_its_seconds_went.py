# WARP3/projects/behemoth_eye/eye/tests/test_a_class_says_where_its_seconds_went.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_class_says_where_its_seconds_went.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/phase_clock.py (PhaseClock); eye/eye.py and eye/warp_eye.py read as text (ast) - no torch needed.
#  Description:
#    A train_eye turn (2026-12-04 11:41 UTC, 634 s) taught eight of nine classes as "a weighted block (out of
#    time)" and could not say where the seconds went. Codex 778 asked for preparing, held reading and fitting apart
#    on the same receipt. Eye.train_set now marks its phases on a PhaseClock kept as Eye.last_set_phases, and
#    WarpEye.train_pending puts each class's (`where_the_time_went`) on the receipt, with the phase it was in when
#    its time ran out and what its block then took. BUILD_LOG 2625.
#  User intention (Andrew, 2026-10-02): "long waits for a possible failure are not acceptable".
# ============================================================================
from __future__ import annotations

import ast
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.phase_clock import PhaseClock  # noqa: E402
from projects.behemoth_eye.eye import phase_clock  # noqa: E402

HERE = Path(__file__).resolve().parents[1]


def test_return_snapshots_phases_before_later_work_and_returns_copies(monkeypatch):
    """Intention: normal return closes the running phase; later fallback/report time cannot enter it."""
    now = [100.0]
    monkeypatch.setattr(phase_clock, "time", SimpleNamespace(monotonic=lambda: now[0]))
    answer = object()

    @phase_clock.phases_at_exit
    def train(me, seconds):
        """Intention: stand-in training with one preparation second and two held-reading seconds."""
        me.last_set_phases = PhaseClock(seconds)
        now[0] += 1
        me.last_set_phases.into("held_reading")
        now[0] += 2
        return answer

    me = SimpleNamespace()
    assert train(me, 3.0) is answer
    now[0] += 5
    said = me.last_set_phases.said()
    assert said["total"] == 3.0 and said["phases"] == {"preparing": 1.0, "held_reading": 2.0}
    assert said["interval"] == "train_set until exit; fallback block separate"
    said["phases"]["held_reading"] = 999
    assert me.last_set_phases.said()["phases"]["held_reading"] == 2.0


def test_exception_snapshots_at_exit_and_preserves_the_exception(monkeypatch):
    """Intention: a budget exception passes through unchanged, with phases stopped before its handler runs."""
    now = [100.0]
    monkeypatch.setattr(phase_clock, "time", SimpleNamespace(monotonic=lambda: now[0]))
    problem = TimeoutError("budget expired")

    @phase_clock.phases_at_exit
    def train(me):
        """Intention: stand-in fitting that expires after three seconds."""
        me.last_set_phases = PhaseClock(3.0, first="fitting")
        now[0] += 3
        raise problem

    me = SimpleNamespace()
    with pytest.raises(TimeoutError) as caught:
        train(me)
    assert caught.value is problem
    now[0] += 5
    assert me.last_set_phases.said()["phases"] == {"fitting": 3.0}
    assert me.last_set_phases.said()["total"] == 3.0


def test_each_phase_keeps_its_own_seconds_and_the_running_one_is_counted(monkeypatch):
    """Intention: time goes to the phase that was running; the one running when read is counted up to then."""
    ticks = iter((100.0, 100.02, 100.04, 100.07))
    monkeypatch.setattr(phase_clock, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    clock = PhaseClock(5.0)
    clock.into("held_reading")
    clock.into("fitting")
    said = clock.said()
    assert said["phases"] == {"preparing": 0.02, "held_reading": 0.02, "fitting": 0.03}
    assert said["ended_in"] == "fitting" and said["given"] == 5.0
    assert said["total"] == 0.07


def test_a_phase_returned_to_adds_up(monkeypatch):
    """Intention: held reading done before and after the rounds is one sum."""
    ticks = iter((100.0, 100.001, 100.011, 100.014, 100.024, 100.034))
    monkeypatch.setattr(phase_clock, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    clock = PhaseClock()
    clock.into("held_reading")
    clock.into("fitting")
    clock.into("held_reading")
    said = clock.said()
    assert said["phases"] == {"preparing": 0.001, "held_reading": 0.02, "fitting": 0.003}
    assert said["given"] is None and said["total"] == 0.024
    again = clock.said()
    assert again["phases"]["held_reading"] == 0.03 and again["total"] == 0.034


def _function(path: Path, cls: str, name: str) -> ast.FunctionDef:
    """Intention: one method, read from its file."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ClassDef) and node.name == cls:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == name:
                    return item
    raise AssertionError(f"{cls}.{name} not found")


def test_train_set_marks_its_phases_on_the_eye():
    """Intention: Eye.train_set opens the clock as Eye.last_set_phases and moves it into each phase."""
    method = _function(HERE / "eye.py", "Eye", "train_set")
    source = ast.unparse(method)
    assert "self.last_set_phases = PhaseClock(seconds)" in source
    for phase in ("held_reading", "fitting", "preparing", "after"):
        assert f"clock.into('{phase}')" in source, phase


def test_real_train_set_snapshots_on_all_exit_paths():
    """Intention: the real method has the exit wrapper, rather than a snapshot only at the report call."""
    method = _function(HERE / "eye.py", "Eye", "train_set")
    assert "phases_at_exit" in [ast.unparse(item) for item in method.decorator_list]


def test_each_class_on_the_receipt_says_where_its_time_went():
    """Intention: train_pending clears the clock for each class and puts it on both the taught and the
    out-of-time entries. (BUILD_LOG 2709: read from _train_pending, the body train_pending runs inside its SidesOnce.)"""
    source = ast.unparse(_function(HERE / "warp_eye.py", "WarpEye", "_train_pending"))
    cleared = [n for n in ast.walk(_function(HERE / "warp_eye.py", "WarpEye", "_train_pending"))
               if isinstance(n, ast.Assign) and "self.eye.last_set_phases" in ast.unparse(n.targets[0])]
    assert cleared and ast.unparse(cleared[0].value) in ("(None, None)", "None, None")
    assert source.count("'where_the_time_went': self._where_the_time_went(") == 2
    helper = ast.unparse(_function(HERE / "warp_eye.py", "WarpEye", "_where_the_time_went"))
    assert "last_set_phases" in helper and "class_given" in helper
