# WARP3/warp2/pieces_book/tests/test_first_walk_keeps_backend_evidence.py
# Pathway   : warp2/pieces_book/tests/test_first_walk_keeps_backend_evidence.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/{parts,timing}.py; numpy, pytest; stdlib collections, types.
# Description: Observe the actual first backend decision and call without warming or rerunning it.
# User intention: Andrew requires measured compute; a slow first candidate does not prove a cache or encoding cause.
"""The first real walk retains readiness, backend and available dispatcher evidence."""
from collections import Counter
from types import SimpleNamespace

import numpy as np
import pytest

from warp2.pieces_book import parts
from warp2.pieces_book.compiled import door
from warp2.pieces_book.timing import TimedTurn


def test_actual_compiled_route_is_observed_only_on_first_call(tmp_path, monkeypatch):
    """Intention: no synthetic warm-up, no repeated diagnostic snapshots and no changed calls."""
    calls = []
    monkeypatch.setattr(door, "ready", lambda: True)
    def walked(*args):
        """Intention: count actual selected-backend calls."""
        calls.append("compiled")
        return {"coded": b'exact'}
    monkeypatch.setattr(door, "walk_fast", walked)
    snapshots = []
    def snapshot():
        """Intention: stand in for the selected dispatchers' metadata before and after this call."""
        snapshots.append(len(calls))
        return {"run_write": {"cache_hits": len(calls)}}
    monkeypatch.setattr(parts, "_compiled_snapshot", snapshot, raising=False)
    with TimedTurn(tmp_path) as recording:
        assert parts._walk_one(np.arange(3), [], ()) == {"coded": b'exact'}
        parts._walk_one(np.arange(3), [], ())
    assert calls == ["compiled", "compiled"] and snapshots == [0, 1]
    readiness, body = recording.kept()["events"]
    assert readiness["stage"] == "first_walk_readiness"
    assert readiness["detail"]["compiled_ready"] is True
    assert body["stage"] == "first_walk_body" and body["detail"]["backend"] == "compiled"
    assert body["detail"]["fields"] == 3
    assert body["detail"]["dispatchers_before"]["run_write"]["cache_hits"] == 0
    assert body["detail"]["dispatchers_after"]["run_write"]["cache_hits"] == 1


def test_python_route_is_named_without_compiled_metadata(tmp_path, monkeypatch):
    """Intention: missing numba is an observed Python route, never a guessed compiled call."""
    monkeypatch.setattr(door, "ready", lambda: False)
    monkeypatch.setattr(parts, "walk_file", lambda *args: {"coded": b'python'})
    with TimedTurn(tmp_path) as recording:
        assert parts._walk_one(np.arange(2), [], ())["coded"] == b'python'
    readiness, body = recording.kept()["events"]
    assert readiness["detail"]["compiled_ready"] is False
    assert body["detail"]["backend"] == "python"
    assert body["detail"]["dispatchers_before"] is None
    assert body["detail"]["dispatchers_after"] is None


def test_readiness_error_is_kept_and_propagated(tmp_path, monkeypatch):
    """Intention: a failed readiness call is not reported as a successful fallback."""
    def failed():
        """Intention: simulate a real non-import failure."""
        raise OSError("cache unreadable")
    monkeypatch.setattr(door, "ready", failed)
    with pytest.raises(OSError, match="cache unreadable"), TimedTurn(tmp_path) as recording:
        parts._walk_one(np.arange(2), [], ())
    event = recording.kept()["events"][0]
    assert event["detail"]["compiled_ready"] is None
    assert event["error"]["message"] == "cache unreadable"


def test_dispatcher_metadata_distinguishes_empty_counters_from_unavailable():
    """Intention: known empty counters are zero, absent metadata remains unknown."""
    known = SimpleNamespace(signatures=[], stats=SimpleNamespace(cache_hits=Counter(), cache_misses=Counter()))
    assert parts._dispatcher_stats(known) == {"signatures": 0, "cache_hits": 0, "cache_misses": 0}
    assert parts._dispatcher_stats(SimpleNamespace()) == {"signatures": None, "cache_hits": None, "cache_misses": None}


def test_ordinary_call_does_not_collect_metadata(tmp_path, monkeypatch):
    """Intention: non-observed helper callers do not acquire extra load/snapshot work."""
    monkeypatch.setattr(door, "ready", lambda: True)
    monkeypatch.setattr(door, "walk_fast", lambda *args: {"coded": b'exact'})
    def forbidden():
        """Intention: metadata collection outside an observer is a regression."""
        raise AssertionError("extra snapshot")
    monkeypatch.setattr(parts, "_compiled_snapshot", forbidden, raising=False)
    assert parts._walk_one(np.arange(2), [], ()) == {"coded": b'exact'}
    assert list(tmp_path.iterdir()) == []
