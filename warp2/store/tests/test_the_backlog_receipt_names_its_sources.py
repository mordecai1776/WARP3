# WARP3/warp2/store/tests/test_the_backlog_receipt_names_its_sources.py
# Pathway   : the raw capture backlog's receipt (warp2/store/raw_captures.py ReadCost.source, _turn_counts, batch).
# Used by   : pytest (targeted; small fixtures only); CHECK_FIXES.bat.
# Uses      : warp2/store/raw_captures.py, projects/behemoth_eye/eye/in_flight_capture.py (writes generations).
# Description: BUILD_LOG 3060 (Muse 3975): the fixed part of the memory guard keeps where it came from (when, size,
#              growth) and says so in words when it was never kept; each turn's receipt carries the waiting count at
#              its start, the generations that arrived during it, and how many were held back with the reason.
# User intention (Andrew, 2026-11-01): "everything it makes should be dehydrated when it makes it and put into the
#              kg right then."
from __future__ import annotations

import json

from projects.behemoth_eye.eye.in_flight_capture import InFlightCapture
from warp2.store import raw_captures
from warp2.store.raw_captures import ReadCost


# Intention: small generations written the way the live capture writes them.
def _write(state, count, start=0):
    capture = InFlightCapture(archive_dir=state / "archive" / "raw_capture", child_mark="t", pace_seconds=0.0)
    for n in range(start, start + count):
        capture.maybe_capture_paced(f"c{n % 2}", "p", "b", n, compact_records={"n": n, "rows": list(range(50))},
                                    tag_summary={}, force=True)


# Intention: checks that the fixed part keeps its source, and that the source survives being kept and loaded.
def test_the_fixed_part_keeps_where_it_came_from(tmp_path):
    cost = ReadCost()
    assert cost.source() == "nothing measured yet"
    assert cost.learn(300, 50 * 2**20)
    assert cost.source()["size_bytes"] == 300 and cost.source()["grew_mb"] == 50.0
    (tmp_path / "archive").mkdir()
    cost.keep(tmp_path)
    assert ReadCost.load(tmp_path).source()["grew_mb"] == 50.0


# Intention: checks that a fixed part learned before its source was kept says so in words, never blank.
def test_a_fixed_part_without_a_source_says_so(tmp_path):
    (tmp_path / "archive").mkdir()
    (tmp_path / "archive" / raw_captures.COST_NAME).write_text(json.dumps({"fixed": 1000.0, "per_byte": 7.4}))
    assert "not kept" in ReadCost.load(tmp_path).source()


# Intention: checks that a turn's receipt shows the start count, arrivals, held back with why, and the fixed source.
def test_a_turn_receipt_shows_start_arrived_and_held_back(tmp_path, monkeypatch):
    state = tmp_path / "state"
    _write(state, 2)
    monkeypatch.setattr(raw_captures, "LIVE_SECONDS", 0.0)
    gb = 2**30
    monkeypatch.setattr("warp2.work.memory_gate.free_commit_bytes", lambda: 4 * gb)
    monkeypatch.setattr("warp2.work.memory_gate.floor_bytes", lambda: 1 * gb)
    monkeypatch.setattr(raw_captures, "_peak", lambda: 0)
    real_settle = raw_captures.settle

    # Intention: a stand-in settle that lets one new generation arrive mid-turn, as the live capture would.
    def settle_and_one_arrives(store, st, entry, records=None):
        if not getattr(settle_and_one_arrives, "done", False):
            settle_and_one_arrives.done = True
            _write(state, 1, start=10)
        return real_settle(store, st, entry, records)

    monkeypatch.setattr(raw_captures, "settle", settle_and_one_arrives)
    done = raw_captures.batch(state, seconds=30)
    assert done["left_at_start"] == 2
    assert done["arrived_during_turn"] == 1
    assert done["held_back"] == 0 and done["held_back_why"] == "none held back"
    assert done["fixed_from"] == "nothing measured yet"
