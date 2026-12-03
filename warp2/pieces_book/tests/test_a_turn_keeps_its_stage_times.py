# WARP3/warp2/pieces_book/tests/test_a_turn_keeps_its_stage_times.py
# Pathway   : warp2/pieces_book/tests/test_a_turn_keeps_its_stage_times.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/{timing,warp_turn,by_cut}.py; warp2/store/store.py.
# Description: The real keeper returns exact bytes while separately retaining the stages it reached.
# User intention: Andrew requires measured work; unallocated duration is not a startup measurement.
"""Stage measurements survive failure and do not change the keeper's bytes."""
import json
import os

import pytest


def test_real_file_round_trip_has_separate_stage_times(tmp_path, monkeypatch):
    """Intention: actual one_turn -> cut selection -> alone keeping is wired, not merely the recorder API."""
    from warp2.pieces_book import warp_turn
    from warp2.pieces_book.by_cut import back_any
    from warp2.store.store import store_home
    monkeypatch.setattr(warp_turn, "touched", lambda *args: {"why": "test stand-in"})
    state = tmp_path / "state"
    folder = store_home(state).joinpath(*warp_turn.SOURCE)
    folder.mkdir(parents=True)
    raw = bytes(range(32)) * 2
    path = folder / "one.bin"
    path.write_bytes(raw)
    value = warp_turn.one_turn(state)
    measured = value["pieces_timing"]
    stages = {e["stage"] for e in measured["events"]}
    assert {"turn", "vault_setup", "keeping", "cut_selection", "keep_on_shelf",
            "file_mining", "file_write_parts", "file_read_back", "vault_touch"} <= stages
    assert all(e["pid"] == os.getpid() and e["seconds"] >= 0 and e["error"] is None
               for e in measured["events"])
    assert json.loads((state / measured["relative_path"]).read_text()) == measured
    assert path.read_bytes() == raw
    assert back_any(store_home(state) / warp_turn.HOME, path.name, lambda *a, **k: None) == raw


def test_in_flight_and_failed_stages_are_retained_with_context_reset(tmp_path):
    """Intention: a cut/failed operation leaves its reached boundary; no synthetic zero for an unfinished stage."""
    from warp2.pieces_book.timing import TimedTurn, phase
    with pytest.raises(ValueError, match="readback differs"), TimedTurn(tmp_path) as recording:
        with phase("outer"):
            with phase("read_back"):
                live = json.loads(recording.path.read_text())
                assert live["events"][1]["end"] is None and live["events"][1]["seconds"] is None
                assert live["events"][1]["parent"] == 0
                raise ValueError("readback differs")
    kept = json.loads(recording.path.read_text())
    assert all(e["error"] == {"type": "ValueError", "message": "readback differs"} for e in kept["events"])
    assert all(e["seconds"] >= 0 for e in kept["events"])
    with phase("outside"):
        pass
    assert len(recording.kept()["events"]) == 2


def test_no_timing_context_creates_no_diagnostic_and_runs_normally(tmp_path):
    """Intention: CLI/other callers of keep helpers retain their ordinary behavior without a turn observer."""
    from warp2.pieces_book.timing import phase
    with phase("not observed"):
        result = "body ran"
    assert result == "body ran" and list(tmp_path.iterdir()) == []


def test_elapsed_uses_monotonic_time_and_parent_intervals_overlap(tmp_path, monkeypatch):
    """Intention: a wall-clock correction cannot corrupt durations or turn nested intervals into additive work."""
    from warp2.pieces_book import timing
    ticks = iter([10., 11., 14., 18.])
    walls = iter([1000., 900., 800., 700.])
    monkeypatch.setattr(timing.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(timing.time, "time", lambda: next(walls))
    with timing.TimedTurn(tmp_path) as recording:
        with timing.phase("keeping"):
            with timing.phase("file_read_back"):
                pass
    outer, inner = recording.kept()["events"]
    assert outer["seconds"] == 8. and inner["seconds"] == 3.
    assert inner["parent"] == 0 and outer["parent"] is None
    assert outer["end"]["wall_time"] < outer["start"]["wall_time"]


def test_one_turn_failure_preserves_keeping_error_and_skips_vault_touch(tmp_path, monkeypatch):
    """Intention: actual outer wiring records a keeper failure and still raises it to its caller."""
    from warp2.pieces_book import warp_turn
    monkeypatch.setattr(warp_turn.vault_way, "use", lambda home: None)
    def failed(state):
        """Intention: a failed keep is never replaced by successful diagnostic data."""
        raise OSError("source unreadable")
    monkeypatch.setattr(warp_turn, "_keeping", failed)
    with pytest.raises(OSError, match="source unreadable"):
        warp_turn.one_turn(tmp_path)
    files = list((tmp_path / "diagnostics" / "pieces_book_turns").glob("*.json"))
    assert len(files) == 1
    events = json.loads(files[0].read_text())["events"]
    assert "vault_touch" not in {e["stage"] for e in events}
    assert next(e for e in events if e["stage"] == "keeping")["error"]["message"] == "source unreadable"
