# WARP3/warp2/control/tests/test_both_blind_has_its_own_alarm.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_both_blind_has_its_own_alarm.py
#  Uses      : warp2/control/both_blind.py, warp2/control/supervisor.py,
#              warp2/control/stall_trial.py (its Scratch), warp2/control/watcher.py.
#  Description:
#    Both readers blind at once (runner {} and watcher None) is its own
#    alarm: one line when the spell starts, one when it ends, and the
#    supervisor's record says "both_blind" while it lasts. A readable state
#    raises nothing. Fails on the old code (no alarm, no module).
#  User intention (Andrew, 2026-10-16: "get everything in working order";
#    relay Grok 892, Claude 812 - BUILD_LOG 2468).
# ============================================================================
"""Both readers blind at once has its own alarm."""
from __future__ import annotations

import json
import time

from warp2.control import stall_trial
from warp2.control.both_blind import BothBlind, readers_blind


def _lines(state):
    """Intention: the alarm's kept lines, in order."""
    path = state / "diagnostics" / "both_blind.jsonl"
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []


def test_a_readable_state_raises_nothing(tmp_path):
    """Intention: journal and beat both readable - no spell, no line."""
    box = stall_trial.Scratch(tmp_path / "s")
    box.fresh(time.time())
    assert readers_blind(box.root)["both_blind"] is False
    assert BothBlind().look(box.root) == {}
    assert _lines(box.root) == []


def test_a_blind_spell_is_written_once_at_start_and_once_at_end(tmp_path):
    """Intention: the shared path gone - one start line on the first look, none on the next, one end line with
    how long it lasted once both read again."""
    box = stall_trial.Scratch(tmp_path / "s")
    box.fresh(time.time())
    box.hide()
    alarm = BothBlind()
    first = alarm.look(box.root)
    again = alarm.look(box.root)
    assert first["both_blind"] is True and again["both_blind"] is True
    for folder in (box.journal.parent, box.beat.parent):
        folder.with_name(folder.name + ".hidden").rename(folder)
    assert alarm.look(box.root) == {}
    events = [row["event"] for row in _lines(box.root)]
    assert events == ["both_blind_started", "both_blind_ended"]
    assert all(row["live"] is True and set(row["clocks"]) == {"wall", "monotonic"} for row in _lines(box.root))


def test_the_supervisor_record_says_both_blind(tmp_path, monkeypatch):
    """Intention: with nothing readable, the supervisor's own record carries the open spell."""
    from warp2.control.files import ControlFiles
    from warp2.control.supervisor import RunnerSupervisor
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    files = ControlFiles(tmp_path / "state")
    files.ready()
    supervisor = RunnerSupervisor()
    supervisor._record(files, "missing")
    row = json.loads(files.supervision.read_text(encoding="utf-8"))
    assert row["both_blind"]["both_blind"] is True
    assert _lines(files.state)[0]["event"] == "both_blind_started"
