# WARP3/warp2/store/tests/test_a_fixed_cost_never_becomes_a_cost_per_byte.py
# Pathway   : the raw capture backlog's memory guard (warp2/store/raw_captures.py ReadCost, batch).
# Used by   : pytest (targeted; small fixtures only); CHECK_FIXES.bat.
# Uses      : warp2/store/raw_captures.py, projects/behemoth_eye/eye/in_flight_capture.py (writes generations).
# Description: one tiny generation that grew a lot on its settle must not make every later generation "need"
#              terabytes (BUILD_LOG 3059: 2,033 held back since Dec 10 by a kept ratio of 2,367,337 bytes a byte).
#              The growth is kept as a fixed part; the per-byte part learns only from big generations; both only rise;
#              an old bare ratio is kept in the file, unread.
# User intention (Andrew, 2026-11-01): "everything it makes should be dehydrated when it makes it and put into the
#              kg right then."
from __future__ import annotations

import json

from projects.behemoth_eye.eye.in_flight_capture import InFlightCapture
from warp2.store import raw_captures
from warp2.store.raw_captures import ReadCost


def _write(state, count):
    """Intention: small generations written the way the live capture writes them."""
    capture = InFlightCapture(archive_dir=state / "archive" / "raw_capture", child_mark="t", pace_seconds=0.0)
    for n in range(count):
        capture.maybe_capture_paced(f"c{n % 2}", "p", "b", n, compact_records={"n": n, "rows": list(range(50))},
                                    tag_summary={}, force=True)


def test_a_big_growth_on_a_tiny_generation_is_kept_as_fixed_not_per_byte():
    """Intention: 400 MB grown on a 200-byte settle is a fixed part, so a 3 MB generation needs ~400 MB, not TB."""
    cost = ReadCost()
    assert cost.learn(200, 400 * 2**20)
    assert cost.per_byte == raw_captures.FIRST_PER_BYTE
    assert cost.need(3 * 2**20) < 500 * 2**20
    assert not cost.learn(200, 100 * 2**20)  # only rises


def test_a_big_generation_still_teaches_the_cost_per_byte():
    """Intention: the guard still learns to be more careful from a generation big enough for size to dominate."""
    cost = ReadCost()
    assert cost.learn(32 * 2**20, 32 * 2**20 * 20)
    assert cost.per_byte == 20


def test_an_old_bare_ratio_is_kept_unread_and_the_backlog_settles_again(tmp_path, monkeypatch):
    """Intention: the Dec 10 ratio (no record of what it came from) no longer holds every generation back."""
    state = tmp_path / "state"
    _write(state, 2)
    (state / "archive" / raw_captures.COST_NAME).write_text(json.dumps({"per_byte": 2367337.227}), encoding="utf-8")
    monkeypatch.setattr(raw_captures, "LIVE_SECONDS", 0.0)
    gb = 2**30
    monkeypatch.setattr("warp2.work.memory_gate.free_commit_bytes", lambda: 4 * gb)
    monkeypatch.setattr("warp2.work.memory_gate.floor_bytes", lambda: 1 * gb)
    monkeypatch.setattr(raw_captures, "_peak", lambda: 0)
    done = raw_captures.batch(state, seconds=30)
    assert done["settled"] == 2 and done["waited"] == 0
    cost = ReadCost.load(state)
    assert cost.old_per_byte == 2367337.227 and cost.per_byte == raw_captures.FIRST_PER_BYTE
