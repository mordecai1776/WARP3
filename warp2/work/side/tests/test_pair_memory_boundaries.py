# WARP3/warp2/work/side/tests/test_pair_memory_boundaries.py
# Pathway   : picture child / per-pair boundary memory observations.
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : pair_memory.py, picture_device.py; pytest and stdlib fixtures.
# Description: check identity gates, missing counters, exception and lifetimes.
# User intention: memory investigation must preserve model operands and results.
import json
import os
from types import SimpleNamespace
import weakref

import pytest

from warp2.work.side import picture_device as device
from warp2.work.side import pair_memory as memory


class Input:
    shape = (12, 512)

    def numel(self):
        return 12 * 512

    def element_size(self):
        return 4


def _active(tmp_path, monkeypatch):
    rows = []
    trial = SimpleNamespace(eye_home=tmp_path.resolve(), _write=rows.append)
    monkeypatch.setattr(device, "_CASCADE_OBSERVER", (trial, "owned-mark", os.getpid()))
    return trial, rows


def test_boundary_samples_do_not_claim_transient_peaks_or_pair_ownership(tmp_path, monkeypatch):
    _, rows = _active(tmp_path, monkeypatch)
    counters = iter([{"private_mb": 100, "working_mb": 60}, {"private_mb": 120, "working_mb": 65}])
    monkeypatch.setattr(memory, "_process_memory", lambda: next(counters))
    times = iter([7.0, 9.5])
    monkeypatch.setattr(memory.time, "perf_counter", lambda: next(times))
    result = object()
    with memory.observe_pair_strength(tmp_path, "cascade", 3, "cat", Input()):
        returned = result
    assert returned is result
    row, = rows
    assert row["mark"] == "owned-mark" and row["cascade_id"] == "cascade"
    assert row["cycle"] == 3 and row["pair"] == "cat"
    assert row["boundary_sample_count"] == row["private_sample_count"] == 2
    assert row["boundary_spacing_seconds"] == 2.5
    assert row["boundary_private_max_mb"] == 120
    assert row["input_logical_bytes"] == 12 * 512 * 4
    assert row["input_shape"] == [12, 512] and row["outcome"] == "returned"
    assert "not a transient peak or pair ownership" in row["coverage"]
    json.dumps(row)  # Scalar record, with no tensor/object retained in the sink.


def test_standalone_foreign_state_and_foreign_pid_never_sample(tmp_path, monkeypatch):
    def forbidden():
        raise AssertionError("a foreign Eye was sampled")
    monkeypatch.setattr(memory, "_process_memory", forbidden)
    monkeypatch.setattr(device, "_CASCADE_OBSERVER", None)
    with memory.observe_pair_strength(tmp_path, "c", 1, "cat", object()):
        pass
    trial, rows = _active(tmp_path, monkeypatch)
    with memory.observe_pair_strength(tmp_path / "foreign", "c", 1, "cat", object()):
        pass
    monkeypatch.setattr(device, "_CASCADE_OBSERVER", (trial, "mark", -1))
    with memory.observe_pair_strength(tmp_path, "c", 1, "cat", object()):
        pass
    assert rows == []


def test_counter_failure_and_write_failure_do_not_replace_model_exception(tmp_path, monkeypatch):
    trial, _ = _active(tmp_path, monkeypatch)
    notes = []
    monkeypatch.setattr(memory, "noted", lambda *args: notes.append(args))
    def broken():
        raise OSError("counter unavailable")
    monkeypatch.setattr(memory, "_process_memory", broken)
    trial._write = lambda row: (_ for _ in ()).throw(OSError("sink unavailable"))
    error = RuntimeError("model failure")
    with pytest.raises(RuntimeError) as caught:
        with memory.observe_pair_strength(tmp_path, "c", 1, "cat", Input()):
            raise error
    assert caught.value is error
    assert [n[0] for n in notes] == ["pair_memory.sample", "pair_memory.sample", "pair_memory.end"]


def test_missing_counters_are_unknown_and_failed_call_is_recorded(tmp_path, monkeypatch):
    _, rows = _active(tmp_path, monkeypatch)
    monkeypatch.setattr(memory, "_process_memory", lambda: {"failed": 5})
    with pytest.raises(ValueError):
        with memory.observe_pair_strength(tmp_path, "c", 1, "cat", Input()):
            raise ValueError("failed read")
    row, = rows
    assert row["outcome"] == "raised" and row["boundary_sample_count"] == 2
    assert row["private_sample_count"] == 0 and row["boundary_private_max_mb"] is None
    assert row["before"] == row["after"] == {}


def test_observer_does_not_keep_the_input_alive(tmp_path, monkeypatch):
    _, rows = _active(tmp_path, monkeypatch)
    monkeypatch.setattr(memory, "_process_memory", lambda: {})
    inputs = Input()
    held = weakref.ref(inputs)
    with memory.observe_pair_strength(tmp_path, "c", 1, "cat", inputs):
        del inputs
        assert held() is None
    assert rows[0]["input_shape"] == [12, 512]


def test_concept_bridge_uses_the_existing_sink_with_cascade_identity(tmp_path, monkeypatch):
    from projects.behemoth_eye.eye.concept_cycle import pair_memory_scope
    _, rows = _active(tmp_path, monkeypatch)
    monkeypatch.setattr(memory, "_process_memory", lambda: {"private_mb": 12})
    run = SimpleNamespace(timing=SimpleNamespace(cascade_id="real-run"))
    with pair_memory_scope(tmp_path, run, 4, "whiskers", Input()):
        pass
    assert rows[0]["cascade_id"] == "real-run" and rows[0]["pair"] == "whiskers"
