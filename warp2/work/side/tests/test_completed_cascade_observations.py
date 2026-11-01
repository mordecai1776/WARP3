# WARP2/warp2/work/side/tests/test_completed_cascade_observations.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_completed_cascade_observations.py
#  Used by   : pytest (warp2/run_tests.py); CHECK_FIXES.bat.
#  Uses      : warp2/work/side/picture_device.py (DeviceTrial, record_completed_cascade); stdlib fixtures.
#  Description: completed observation scopes are kept without changing training or device outcomes (Codex 529).
#  User intention: measurements are kept whole.
# ============================================================================
"""Completion of a cascade is durable even if its enclosing image later fails."""
import ast
import json
import logging
import pytest
from pathlib import Path
from types import SimpleNamespace

from warp2.work.side import picture_device as device


class QuietWatch:
    """No background sampler or machine counters in these ledger tests."""
    def __init__(self, *args):
        pass

    def start(self):
        return self

    def stop(self):
        pass


def test_only_the_active_trials_own_completed_cascade_is_retained(tmp_path, monkeypatch):
    """No observer, foreign folders, other observations or unfinished calls add events."""
    monkeypatch.setattr(device, "_CASCADE_OBSERVER", None)
    monkeypatch.setattr(device, "SizeWatch", QuietWatch)
    trial = device.DeviceTrial(tmp_path)
    observation = {"kind": "look", "piece": "piece 1", "cascade_timing": {
        "cascade_id": "one", "current_phase": None, "completed_seconds": {"tag_read": 4}}}
    device.record_completed_cascade(trial.eye_home, observation)
    assert not trial.path.exists()
    mark = trial.begin("cpu", True)
    device.record_completed_cascade(tmp_path / "another-eye", observation)
    device.record_completed_cascade(trial.eye_home, dict(observation, kind="action"))
    unfinished = dict(observation, cascade_timing=dict(observation["cascade_timing"], current_phase="tag_read"))
    device.record_completed_cascade(trial.eye_home, unfinished)
    device.record_completed_cascade(trial.eye_home, dict(observation, cascade_timing={"cascade_id": "unknown"}))
    assert len(device._lines(trial.path)) == 1
    device.record_completed_cascade(trial.eye_home, observation)
    trial.end(mark, "raised")
    device.record_completed_cascade(trial.eye_home, observation)
    lines = device._lines(trial.path)
    assert [line["event"] for line in lines] == ["start", "cascade_completed", "end"]
    assert lines[1]["mark"] == mark and lines[1]["cascade_id"] == "one"
    assert lines[1]["partial"] is False and "not a full image" in lines[1]["coverage"]
    assert lines[1]["scope"] == "completed_cascade_wrapped_host_phases"
    assert lines[2]["how"] == "raised" and device._CASCADE_OBSERVER is None
    baseline = tmp_path / "without-cascade-events.jsonl"
    baseline.write_text("".join(json.dumps(line) + "\n" for line in lines if line["event"] != "cascade_completed"))
    with_events, without_events = device.DeviceRecord(trial.path), device.DeviceRecord(baseline)
    assert with_events.started == without_events.started and with_events.finished == without_events.finished


def test_real_now_observation_still_writes_when_optional_sink_fails(tmp_path, monkeypatch):
    """Run the actual _now method body with no Eye/model construction or training."""
    import sys
    source = Path(__file__).resolve().parents[4] / "projects/behemoth_eye/eye/warp_eye.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    method = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_now")
    module = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
    def broken(home, observation):
        raise OSError("measurement sink unavailable")
    monkeypatch.setitem(sys.modules, "warp2.work.side.picture_device",
                        SimpleNamespace(record_completed_cascade=broken))
    scope = {"json": json, "logging": logging, "_atomic": lambda path, writer: writer(path)}
    exec(compile(module, "actual WarpEye._now", "exec"), scope)
    scope["_now"](SimpleNamespace(home=tmp_path), {"kind": "look"})
    assert json.loads((tmp_path / "now.json").read_text()) == {"kind": "look"}


def test_ui_write_failure_does_not_prevent_completed_observation(tmp_path, monkeypatch):
    """The durable sink is independent of the cockpit file being writable."""
    import sys
    source = Path(__file__).resolve().parents[4] / "projects/behemoth_eye/eye/warp_eye.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    method = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_now")
    received = []
    monkeypatch.setitem(sys.modules, "warp2.work.side.picture_device",
                        SimpleNamespace(record_completed_cascade=lambda home, now: received.append(now)))
    def failed(path, writer):
        raise PermissionError("cockpit locked")
    scope = {"json": json, "logging": logging, "_atomic": failed}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])), "actual _now", "exec"), scope)
    observation = {"kind": "look"}
    with pytest.raises(PermissionError):
        scope["_now"](SimpleNamespace(home=tmp_path), observation)
    assert received == [observation]


def test_sampler_and_completion_writes_remain_whole_json_lines(tmp_path):
    """The two observation producers share one writer lock, without model work."""
    import threading
    trial = device.DeviceTrial(tmp_path)
    def write(kind):
        for i in range(20):
            trial._write({"event": kind, "number": i, "payload": "x" * 300})
    threads = [threading.Thread(target=write, args=(kind,)) for kind in ("size", "cascade_completed")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
        assert not thread.is_alive()
    rows = [json.loads(line) for line in trial.path.read_text().splitlines()]
    assert len(rows) == 40
    assert {(r["event"], r["number"]) for r in rows} == {
        (kind, i) for kind in ("size", "cascade_completed") for i in range(20)}
