# WARP3/warp2/webs/tests/test_meaning_counts_left_by_new_fit.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_counts_left_by_new_fit.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py, warp2/webs/settings.py.
#  Description:
#    The rows that left a meaning web are counted by their NEW fit below
#    the cut beside their OLD strength, as one overlap line, with the rows
#    that left with no fit counted apart by kind and old band. Count only.
#  User intention (Muse 3887, 2026-12-16, BUILD_LOG 3026): "file the
#    overlap, not just the two totals ... Left-with-no-fit stays apart and
#    never counts as a near fail."
# ============================================================================
from __future__ import annotations


def test_the_overlap_line_and_no_fit_kinds():
    """Intention: near by old/new, both, old-only, new-only; no-fit rows apart by kind and old band."""
    from warp2.webs.meaning_webs import ChurnByCut, LeftByNewFit
    intent = frozenset({"t1", "t2", "t3", "t4", "t5"})
    concepts = [("hub", intent)]
    things = {"a": {"t1", "t2", "t3"},          # old near, new 0.6 near -> both
              "b": {"t1", "t2"},                # old near, new 0.4 far -> old_only
              "c": {"t1", "t2", "t3"},          # old far (0.9), new 0.6 near -> new_only
              "d": {"x"},                       # no tag of the intent left -> no fit
              "e": {"t1", "t2", "t3", "t4"},    # apart -> no fit
              "f": {"t1", "t2", "t3", "t4"}}    # still held
    stand = {"a": 0.62, "b": 0.63, "c": 0.9, "d": 0.61, "e": 0.9, "f": 0.8}
    held = {"f": 0.8}
    left = LeftByNewFit(ChurnByCut(0.62))
    left.add(True, stand, held, concepts, things, {("hub", "e")})
    left.add(False, {"z": 0.6}, {}, concepts, things, set())
    got = left.as_dict()
    assert got["count_only"] is True
    assert got["left"] == 5 and got["left_with_fit"] == 3
    assert got["near_left_by_old"] == 3 and got["near_fail_by_new"] == 2
    assert (got["both"], got["old_only"], got["new_only"]) == (1, 1, 1)
    assert got["left_with_no_fit"] == {"no_intent_tag": {"old_near": 1, "old_not_near": 0},
                                       "apart": {"old_near": 0, "old_not_near": 1}}
    no_fit_old_near = sum(v["old_near"] for v in got["left_with_no_fit"].values())
    assert got["near_left_by_old"] == got["both"] + got["old_only"] + no_fit_old_near


def test_the_turn_record_carries_left_by_new_fit(tmp_path, monkeypatch):
    """Intention: a real meaning turn files the line (fails on the old code: the key was not there)."""
    from warp2.webs import home, meaning_webs, settings
    state = tmp_path / "state"
    con = home.db(state)
    with con:
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)",
                        [(f"thing:{i}", "tag:a") for i in range(12)] + [(f"thing:{i}", "tag:b") for i in range(0, 12, 2)])
    con.close()
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    meaning_webs.write(state)
    again = meaning_webs.write(state)["left_by_new_fit"]
    assert again["count_only"] is True and again["left"] == 0
