# WARP3/warp2/room/tests/test_a_torn_footprint_record_stops_and_is_kept.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_torn_footprint_record_stops_and_is_kept.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : warp2/room/footprint.py, warp2/record/kept_file.py, pytest.
#  Description:
#    BUILD_LOG 2873. footprint.json is a kept file: only a missing one means "never measured". A torn one used to be
#    read as "not over the limit" and "due again", and a failed write was swallowed. Now an unreadable one stops
#    with the reason and is left exactly as it was, and the steer writes it whole.
#  User intention (Andrew, 2026-11-06 00:06): "Clean is nothing left behind."
# ============================================================================
"""footprint.json: missing is never measured, torn stops and is kept, written whole."""
from __future__ import annotations

import json

import pytest

from warp2.record.kept_file import UnreadableKept
from warp2.room import footprint


def test_a_torn_record_stops_and_is_left_as_it_is(tmp_path):
    """Intention: a torn footprint.json is not taken as 'under the limit' nor as 'due'; it is kept as it was."""
    (tmp_path / footprint.NOTE).write_text('{"over": 5', encoding="utf-8")
    with pytest.raises(UnreadableKept):
        footprint.over_limit(tmp_path)
    with pytest.raises(UnreadableKept):
        footprint.due(tmp_path)
    assert (tmp_path / footprint.NOTE).read_text(encoding="utf-8") == '{"over": 5'


def test_a_missing_record_is_never_measured(tmp_path):
    """Intention: no footprint.json - not over, and due now."""
    assert footprint.over_limit(tmp_path) is False
    assert footprint.due(tmp_path) is True


def test_the_steer_writes_its_record_whole(tmp_path, monkeypatch):
    """Intention: the steer's record reads back as JSON and no temporary file is left beside it."""
    monkeypatch.setenv("WARP3_SEED_DIR", str(tmp_path / "no_seed"))
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    root = tmp_path / "warp"
    (root / "state").mkdir(parents=True)
    (root / "state" / "a.bin").write_bytes(b"x" * 4096)
    done = footprint.Footprint(root).steer()
    kept = json.loads((root / "state" / footprint.NOTE).read_text(encoding="utf-8"))
    assert kept["after"] == done["after"] and kept["over"] == 0
    assert not list((root / "state").glob("*.tmp"))
