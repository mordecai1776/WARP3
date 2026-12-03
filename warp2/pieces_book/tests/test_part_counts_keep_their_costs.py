# WARP3/warp2/pieces_book/tests/test_part_counts_keep_their_costs.py
# Pathway   : warp2/pieces_book/tests/test_part_counts_keep_their_costs.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/{parts,timing}.py; numpy, pytest.
# Description: Each completed candidate keeps its measured byte cost without changing the smallest-form choice.
# User intention: Andrew requires measured compute and proven forms, rather than choosing a count by guess.
"""Expose the cost of the actual part-count search, preserving its result and failures."""
import json

import numpy as np
import pytest

from warp2.pieces_book import parts
from warp2.pieces_book.timing import TimedTurn, phase


def test_each_candidate_keeps_its_count_and_actual_stream_bytes(tmp_path, monkeypatch):
    """Intention: all original counts are tried; the smaller candidate wins and a tie keeps more parts."""
    calls = []
    def walked(f, ways, named, count):
        """Intention: deterministic candidate costs, with a final tie, expose any changed search or tie rule."""
        calls.append(count)
        return [b'x' * {4: 10, 2: 5, 1: 5}[count]], {"count": count}, "state"
    monkeypatch.setattr(parts, "walk_parts", walked)
    with TimedTurn(tmp_path) as recording, phase("file_write_parts"):
        got = parts.write_parts(np.arange(256), [], ())
    assert calls == [4, 2, 1] and got[1]["count"] == 2
    events = recording.kept()["events"]
    candidates = [e for e in events if e["stage"] == "part_count"]
    assert [e["detail"] for e in candidates] == [
        {"count": 4, "fields": 256, "stream_bytes": 10},
        {"count": 2, "fields": 256, "stream_bytes": 5},
        {"count": 1, "fields": 256, "stream_bytes": 5}]
    assert all(e["parent"] == 0 and e["seconds"] >= 0 and e["error"] is None for e in candidates)
    assert json.loads(recording.path.read_text()) == recording.kept()


def test_failed_candidate_has_no_invented_byte_cost_and_stops_the_search(tmp_path, monkeypatch):
    """Intention: a failed walk still raises and records its own incomplete cost, not a successful candidate."""
    calls = []
    def walked(f, ways, named, count):
        """Intention: fail on the second real search iteration."""
        calls.append(count)
        if count == 2:
            raise ValueError("walk failed")
        return [b'kept'], {}, "state"
    monkeypatch.setattr(parts, "walk_parts", walked)
    with pytest.raises(ValueError, match="walk failed"), TimedTurn(tmp_path) as recording:
        parts.write_parts(np.arange(256), [], ())
    assert calls == [4, 2]
    candidates = recording.kept()["events"]
    assert candidates[-1]["detail"]["stream_bytes"] is None
    assert candidates[-1]["error"] == {"type": "ValueError", "message": "walk failed"}


def test_outside_an_observer_keeps_the_same_result_without_diagnostics(tmp_path, monkeypatch):
    """Intention: plain helper callers retain their candidate selection and create no new record."""
    def walked(f, ways, named, count):
        """Intention: one fitting candidate in a one-field file."""
        return [b'exact'], {"count": count}, "state"
    monkeypatch.setattr(parts, "walk_parts", walked)
    assert parts.write_parts(np.arange(1), [], ())[0] == [b'exact']
    assert list(tmp_path.iterdir()) == []
