# WARP3/warp2/webs/tests/test_meaning_counts_fits_a_later_concept_lowered.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_counts_fits_a_later_concept_lowered.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/webs/later_fit.py (LaterFitCount), warp2/webs/meaning_webs.py (write), warp2/webs/home.py.
#  Description:
#    When two concepts join the same meaning web, the later one's fit stands.
#    The turn's record now counts how often that lowered a thing's fit, the
#    total drop and the worst drop - and the join itself is unchanged.
#  User intention (Muse 3984, 2026-12-18): "First count it, on a natural turn: how
#    many members get lowered this way, by how much in total, and the worst single
#    drop." BUILD_LOG 3070.
# ============================================================================
"""The fits a later concept lowered in the same web are counted, and nothing else changes."""
from __future__ import annotations


def test_lowered_raised_and_same_are_counted():
    """Intention: a thing at 1.0 met again at 0.4 is lowered by 0.6; one raised and one the same are apart."""
    from warp2.webs.later_fit import LaterFitCount
    count = LaterFitCount()
    so_far = {"a": 1.0, "b": 0.5, "c": 0.7}
    count.add(so_far, {"a": 0.4, "b": 0.8, "c": 0.7, "d": 0.6})
    count.add({}, {"e": 1.0})
    got = count.as_dict()
    assert got["count_only"] is True
    assert (got["met_again"], got["lowered"], got["raised"], got["same"]) == (3, 1, 1, 1)
    assert got["total_drop"] == 0.6 and got["worst_drop"] == 0.6
    assert got["webs_with_lowered"] == 1
    assert so_far == {"a": 1.0, "b": 0.5, "c": 0.7}, "counting must not change what the web holds"


def test_the_turn_record_carries_the_later_fit_line(tmp_path, monkeypatch):
    """Intention: a real meaning turn files the line (fails on the old code: the key was not there)."""
    from warp2.webs import home, meaning_webs, settings
    state = tmp_path / "state"
    con = home.db(state)
    with con:
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)",
                        [(f"thing:{i}", "tag:a") for i in range(12)] + [(f"thing:{i}", "tag:b") for i in range(0, 12, 2)])
    con.close()
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.5}[name])
    meaning_webs.write(state)
    line = meaning_webs.write(state)["later_fit"]
    assert line["count_only"] is True
    assert line["lowered"] <= line["met_again"] and line["worst_drop"] >= 0.0
    assert line["met_again"] == line["lowered"] + line["raised"] + line["same"]
