# WARP3/warp2/pieces_book/tests/test_each_vault_sweep_leaves_its_size_and_time.py
# Pathway   : warp2/pieces_book/tests/test_each_vault_sweep_leaves_its_size_and_time.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/{vault_way,timing}.py; numpy; stdlib.
# Description: A vault sub-part sweep and a nearest-number search each leave a timed stage in the turn's receipt.
# User intention: Andrew requires measured compute; the 901 s first part count must be broken down, not guessed.
"""Each vault sweep is timed apart, with how many values it asked and whether it streamed from disk."""
import numpy as np

from warp2.pieces_book import vault_way
from warp2.pieces_book.timing import TimedTurn


def _cold(monkeypatch):
    """Intention: a vault that holds nothing exactly, so every value goes on to the near and sub-part searches."""
    monkeypatch.setitem(vault_way._now, "home", "vault")
    monkeypatch.setitem(vault_way._now, "mark", (1, 1))
    monkeypatch.setitem(vault_way._now, "all", None)
    monkeypatch.setitem(vault_way._now, "tried_all", True)
    vault_way._asked.clear()
    monkeypatch.setattr(vault_way.points, "mark", lambda home: (1, 1))
    monkeypatch.setattr(vault_way.points, "find", lambda home, new: {})
    monkeypatch.setattr(vault_way, "_record_yields", lambda new: None)
    monkeypatch.setattr(vault_way, "_nearest", lambda values: None)
    swept = []
    monkeypatch.setattr(vault_way, "_find_subparts", lambda sought: swept.append(int(sought.size)) or {})
    return swept


def test_a_first_look_times_the_nearest_search_and_the_sweep(tmp_path, monkeypatch):
    """Intention: the stages are named with their sizes; a second look of the same values sweeps nothing."""
    swept = _cold(monkeypatch)
    fields = np.array([123456789, 987654321, 123456789], dtype=np.int64)
    with TimedTurn(tmp_path) as recording:
        vault_way.look(fields)
        vault_way.look(fields)
    events = recording.kept()["events"]
    stages = [e["stage"] for e in events]
    assert stages == ["vault_nearest", "vault_subparts"]
    near, sweep = events
    assert near["detail"] == {"values": 2} and near["seconds"] is not None
    assert sweep["detail"]["values"] == 2 and sweep["detail"]["sought"] == swept[0] > 0
    assert sweep["detail"]["streamed"] is True and sweep["detail"]["hits"] == 0
    assert len(swept) == 1
    vault_way._asked.clear()


def test_without_a_measured_turn_nothing_is_written(tmp_path, monkeypatch):
    """Intention: ordinary callers outside a timed turn keep working as before, with no receipt file."""
    _cold(monkeypatch)
    vault_way.look(np.array([123456789], dtype=np.int64))
    assert not list(tmp_path.iterdir())
    vault_way._asked.clear()
