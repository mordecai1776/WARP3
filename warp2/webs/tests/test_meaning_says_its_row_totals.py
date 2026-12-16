# WARP3/warp2/webs/tests/test_meaning_says_its_row_totals.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_says_its_row_totals.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py, warp2/webs/settings.py.
#  Description:
#    The meaning turn's record says how many member rows stood before the
#    turn, how many stand after, and how many stayed exactly as they were,
#    so "rows joined" can be read as growth or as rows earned again.
#  User intention (Muse 3866, 2026-12-16, BUILD_LOG 3009): "File the
#    before-total and the unchanged count ... put both on the face."
# ============================================================================
from __future__ import annotations


def _tags(state, rows):
    """Intention: the given (thing, tag) rows put into the webs database."""
    from warp2.webs import home
    con = home.db(state)
    with con:
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)", rows)
    con.close()


def test_the_record_carries_row_totals(tmp_path, monkeypatch):
    """Intention: first turn - nothing before, all rows new; a second turn with one more thing - the rest unchanged."""
    from warp2.webs import meaning_webs, settings
    state = tmp_path / "state"
    rows = [(f"thing:{i}", "tag:a") for i in range(12)] + [(f"thing:{i}", "tag:b") for i in range(0, 12, 2)]
    _tags(state, rows)
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    first = meaning_webs.write(state)["row_totals"]
    assert first["rows_before"] == 0 and first["rows_unchanged"] == 0
    assert first["rows_after"] == first["rows_joined_into_new_ids"] >= 12
    _tags(state, [("thing:12", "tag:a")])
    second_record = meaning_webs.write(state)
    second = second_record["row_totals"]
    assert second["rows_before"] == first["rows_after"]
    assert second["rows_after"] == second["rows_unchanged"] + second_record["member_rows_written"]
    assert second["rows_after"] > second["rows_before"] and second["rows_unchanged"] >= 12
    third_record = meaning_webs.write(state)
    third = third_record["row_totals"]
    assert third["rows_before"] == third["rows_after"] == third["rows_unchanged"] == second["rows_after"]


def test_row_totals_count_gone_webs_and_new_ids_apart():
    """Intention: a web no concept matched gives up its rows; a web under a new id counts all its rows as new."""
    from warp2.webs.meaning_webs import RowTotals
    standing = {"w1": {"x": 1.0, "y": 0.5}, "w2": {"z": 1.0}}
    totals = RowTotals(standing)
    totals.add_gone(standing, {"w1": {}, "w3": {}})
    totals.add(True, standing["w1"], {"x": 1.0, "y": 0.75, "v": 1.0})
    totals.add(False, {}, {"q": 1.0, "r": 1.0})
    assert totals.as_dict() == {"rows_before": 3, "rows_after": 5, "rows_unchanged": 1,
                                "rows_joined_into_new_ids": 2, "rows_in_gone_webs": 1}
