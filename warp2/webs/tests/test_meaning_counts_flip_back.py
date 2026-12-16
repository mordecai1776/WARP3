# WARP3/warp2/webs/tests/test_meaning_counts_flip_back.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_counts_flip_back.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py, warp2/webs/settings.py.
#  Description:
#    The meaning turn keeps its near-cut joined and left rows, and the next
#    turn counts how many of them flipped back (left rows back, joined rows
#    gone again), so a two-turn hold can be judged on the record.
#  User intention (Muse 3871, 2026-12-16, BUILD_LOG 3011): "The number that
#    decides is flip-back - how many near rows that left are back next turn,
#    and how many near joined rows leave next turn."
# ============================================================================
from __future__ import annotations

import sqlite3


def test_near_rows_kept_then_counted_back_next_turn():
    """Intention: turn one keeps near joined/left rows only; turn two counts the ones that crossed back."""
    from warp2.webs.meaning_webs import ChurnByCut, FlipBack
    con = sqlite3.connect(":memory:")
    churn = ChurnByCut(0.6)
    one = FlipBack(con, churn)
    one.add("w1", True, {"a": 1.0, "b": 0.62, "c": 0.9}, {"a": 1.0, "c": 0.9, "d": 0.61, "e": 0.9})
    one.add("w2", False, {}, {"x": 0.61})
    one.save()
    assert one.as_dict()["kept_near_joined"] == 1 and one.as_dict()["kept_near_left"] == 1
    two = FlipBack(con, churn)
    two.add_gone({"w1": {}})
    two.add("w1", True, {"a": 1.0, "c": 0.9, "d": 0.61, "e": 0.9}, {"a": 1.0, "b": 0.62, "c": 0.9, "e": 0.9})
    got = two.as_dict()
    assert got["last_turn_near_left"] == 1 and got["back_this_turn"] == 1
    assert got["last_turn_near_joined"] == 1 and got["left_again_this_turn"] == 1
    assert got["last_left_in_gone_webs"] == 0 and got["last_joined_in_gone_webs"] == 0


def test_the_turn_record_carries_flip_back(tmp_path, monkeypatch):
    """Intention: a real meaning turn files flip_back; a turn with nothing changed keeps and finds nothing."""
    from warp2.webs import home, meaning_webs, settings
    state = tmp_path / "state"
    con = home.db(state)
    with con:
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)",
                        [(f"thing:{i}", "tag:a") for i in range(12)] + [(f"thing:{i}", "tag:b") for i in range(0, 12, 2)])
    con.close()
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    meaning_webs.write(state)
    again = meaning_webs.write(state)["flip_back"]
    assert again["back_this_turn"] == 0 and again["left_again_this_turn"] == 0
    assert again["kept_near_joined"] == 0 and again["kept_near_left"] == 0
