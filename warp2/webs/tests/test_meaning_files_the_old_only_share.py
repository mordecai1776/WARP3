# WARP3/warp2/webs/tests/test_meaning_files_the_old_only_share.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_files_the_old_only_share.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py, warp2/webs/settings.py.
#  Description:
#    The old-only rows are counted by the band their new fit fell to, apart
#    from all leavers; the share old_only / (both + old_only) is filed each
#    turn with its 95% range, and pooled over turns with the turn count.
#  User intention (Muse 3891/3893, 2026-12-16, BUILD_LOG 3031): "build
#    old_only_by_new_band beside new_fit_by_band, count only, same bands";
#    small turns are not thrown away but pooled, marked as pooled. Andrew:
#    temperatures, not bars - so the range says how sure, no floor cuts off.
# ============================================================================
from __future__ import annotations


def test_old_only_rows_are_counted_by_their_new_band():
    """Intention: only old-near, new-not-near rows go in old_only_by_new_band (fails on the old code: no key)."""
    from warp2.webs.meaning_webs import ChurnByCut, LeftByNewFit
    intent = frozenset({"t1", "t2", "t3", "t4", "t5"})
    things = {"a": {"t1", "t2", "t3"}, "b": {"t1", "t2"}, "c": {"t1", "t2", "t3"}}
    stand = {"a": 0.62, "b": 0.63, "c": 0.9}
    left = LeftByNewFit(ChurnByCut(0.62))
    left.add(True, stand, {}, [("hub", intent)], things, set())
    got = left.as_dict()
    assert sum(got["old_only_by_new_band"].values()) == got["old_only"] == 1
    band = ChurnByCut(0.62).band(0.4)
    assert got["old_only_by_new_band"] == {band: 1}


def test_the_share_carries_its_range_and_pools_over_turns(tmp_path):
    """Intention: a small turn's range is wide, the pool adds turns and says how many went in."""
    import sqlite3
    from warp2.webs.meaning_webs import OldOnlyShare
    con = sqlite3.connect(tmp_path / "w.db")
    first = OldOnlyShare(con).file(2, 3)
    assert first["count_only"] is True
    assert first["this_turn"]["rows"] == 5 and first["this_turn"]["share"] == 0.6
    assert first["this_turn"]["high"] - first["this_turn"]["low"] > 0.5
    second = OldOnlyShare(con).file(60, 20)
    assert second["pooled"]["turns"] == 2 and second["pooled"]["rows"] == 85
    assert second["pooled"]["old_only"] == 23
    assert second["this_turn"]["high"] - second["this_turn"]["low"] < 0.25
    none = OldOnlyShare(con).file(0, 0)
    assert none["this_turn"]["share"] is None and none["pooled"]["turns"] == 3


def test_the_turn_record_carries_the_share(tmp_path, monkeypatch):
    """Intention: a real meaning turn files old_only_share and the pool grows by one turn each time."""
    from warp2.webs import home, meaning_webs, settings
    state = tmp_path / "state"
    con = home.db(state)
    with con:
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)",
                        [(f"thing:{i}", "tag:a") for i in range(12)] + [(f"thing:{i}", "tag:b") for i in range(0, 12, 2)])
    con.close()
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    meaning_webs.write(state)
    again = meaning_webs.write(state)
    assert "old_only_by_new_band" in again["left_by_new_fit"]
    assert again["old_only_share"]["pooled"]["turns"] == 2


def test_this_turn_carries_the_same_counts_as_the_pool(tmp_path):
    """Intention (BUILD_LOG 3032, Muse 3899): this_turn files both and old_only beside rows, and rows is their sum,
    so the two lines read field by field the same (fails on the old code: no both/old_only on this_turn)."""
    import sqlite3
    from warp2.webs.meaning_webs import OldOnlyShare
    got = OldOnlyShare(sqlite3.connect(tmp_path / "w.db")).file(7, 4)["this_turn"]
    assert got["both"] == 7 and got["old_only"] == 4 and got["rows"] == got["both"] + got["old_only"]


def test_the_mirror_share_is_filed_as_its_own_line(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 3034, Muse 3901): a meaning turn files new_only_share beside old_only_share, the same
    shape, rows = both + new_only, pooled in its own table (fails on the old code: no NewOnlyShare, no line)."""
    import sqlite3
    from warp2.webs import home, meaning_webs, settings
    from warp2.webs.meaning_webs import NewOnlyShare
    con = sqlite3.connect(tmp_path / "w.db")
    got = NewOnlyShare(con).file(6, 2)
    assert got["count_only"] is True and got["this_turn"]["new_only"] == 2 and "old_only" not in got["this_turn"]
    assert got["this_turn"]["rows"] == got["this_turn"]["both"] + got["this_turn"]["new_only"] == 8
    assert got["this_turn"]["share"] == 0.25
    again = NewOnlyShare(con).file(1, 1)
    assert again["pooled"]["turns"] == 2 and again["pooled"]["new_only"] == 3 and again["pooled"]["rows"] == 10
    state = tmp_path / "state"
    db = home.db(state)
    with db:
        db.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)",
                       [(f"thing:{i}", "tag:a") for i in range(12)] + [(f"thing:{i}", "tag:b") for i in range(0, 12, 2)])
    db.close()
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    meaning_webs.write(state)
    turn = meaning_webs.write(state)
    line = turn["new_only_share"]
    assert line["pooled"]["turns"] == 2 and line["pooled"]["new_only"] == turn["left_by_new_fit"]["new_only"] + \
        line["pooled"]["new_only"] - line["this_turn"]["new_only"]
    assert line["this_turn"]["rows"] == line["this_turn"]["both"] + line["this_turn"]["new_only"]
    assert turn["old_only_share"]["pooled"]["turns"] == 2


def test_new_only_rows_are_counted_by_their_old_band():
    """Intention (BUILD_LOG 3035, Muse 3903): only old-not-near, new-near rows go in new_only_by_old_band, by the
    band of their OLD strength (fails on the old code: no key)."""
    from warp2.webs.meaning_webs import ChurnByCut, LeftByNewFit
    intent = frozenset({"t1", "t2", "t3", "t4", "t5"})
    things = {"a": {"t1", "t2", "t3"}, "b": {"t1", "t2", "t3"}, "c": {"t1", "t2"}}
    stand = {"a": 0.9, "b": 0.75, "c": 0.62}
    left = LeftByNewFit(ChurnByCut(0.62))
    left.add(True, stand, {}, [("hub", intent)], things, set())
    got = left.as_dict()
    churn = ChurnByCut(0.62)
    assert sum(got["new_only_by_old_band"].values()) == got["new_only"] == 2
    assert got["new_only_by_old_band"] == {churn.band(0.9): 1, churn.band(0.75): 1}
