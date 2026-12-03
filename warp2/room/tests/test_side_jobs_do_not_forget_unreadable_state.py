"""Odd jobs must not treat corrupt scheduling state as an empty book."""
import pytest

from warp2.record.kept_file import UnreadableKept
from warp2.room.side_step_jobs import _read_json


def test_unreadable_state_stops_and_is_left_unchanged(tmp_path):
    """Intention: a partial file is evidence of a fault, not a fresh start."""
    path = tmp_path / "side_turns.json"
    original = b'{"dehydrate_what_is_not":'
    path.write_bytes(original)
    with pytest.raises(UnreadableKept, match="left as it is"):
        _read_json(path)
    assert path.read_bytes() == original


def test_missing_state_is_fresh_and_existing_state_is_read(tmp_path):
    """Intention: only absence is empty; a valid scheduling mark is retained."""
    path = tmp_path / "side_turns.json"
    assert _read_json(path) == {}
    path.write_text('{"dehydrate_what_is_not": 123.5}', encoding="utf-8")
    assert _read_json(path) == {"dehydrate_what_is_not": 123.5}
