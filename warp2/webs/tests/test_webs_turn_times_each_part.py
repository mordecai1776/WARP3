# WARP2/warp2/webs/tests/test_webs_turn_times_each_part.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/tests/test_webs_turn_times_each_part.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/webs/builder.py, warp2/webs/part_times.py, warp2/store/store.py.
#  Description:
#    A webs turn files each part's seconds on its receipt and names the
#    slowest; a turn cut mid-part is named on the next turn's receipt.
#  User intention (Andrew, 2026-10-16): every fix proven by a test that
#    fails on the old code; asked by Muse-784.
# ============================================================================
from __future__ import annotations

import pytest


def _turn_parts(tmp_path, monkeypatch):
    """Intention: a real store and a builder whose old webs count as eaten."""
    from warp2.store.store import Store, store_home
    from warp2.webs import builder, use_links
    monkeypatch.setattr(builder.settings, "choose", lambda state_dir: {})
    monkeypatch.setattr(builder.eat_old, "eaten", lambda state_dir: True)
    state = tmp_path / "state"
    store = Store(store_home(state), run="webs")
    for _ in range(3):
        use_links.record(state, "build", {"term:sort": 0.5, "term:heap": 0.5}, passed=True)
    return builder, state, store


def test_a_webs_turn_files_the_seconds_of_each_part(tmp_path, monkeypatch):
    """Intention: every part of the turn has its seconds on the receipt, and the slowest is named."""
    builder, state, store = _turn_parts(tmp_path, monkeypatch)
    said = builder.turn(state, store)
    store.close()
    assert said["did"] == "assembled"
    for part in ("catch_up", "use", "tasks", "patterns", "meaning", "web_tags", "labelled", "oracle"):
        assert part in said["seconds"] and said["seconds"][part] >= 0
    assert said["slowest"] in said["seconds"]
    assert "cut_last_time" not in said


def test_a_cut_turn_is_named_on_the_next_receipt(tmp_path, monkeypatch):
    """Intention: when a turn ends in the middle of a part, the next turn says which part and when it began."""
    builder, state, store = _turn_parts(tmp_path, monkeypatch)
    real = builder.meaning_webs.write

    def cut(state_dir):
        raise KeyboardInterrupt("the warp was restarted")
    monkeypatch.setattr(builder.meaning_webs, "write", cut)
    with pytest.raises(KeyboardInterrupt):
        builder.turn(state, store)
    monkeypatch.setattr(builder.meaning_webs, "write", real)
    said = builder.turn(state, store)
    again = builder.turn(state, store)
    store.close()
    assert said["cut_last_time"]["part"] == "meaning" and said["cut_last_time"]["started"]
    assert "cut_last_time" not in again
