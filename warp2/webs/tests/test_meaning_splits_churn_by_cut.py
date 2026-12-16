# WARP3/warp2/webs/tests/test_meaning_splits_churn_by_cut.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_splits_churn_by_cut.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py, warp2/webs/settings.py.
#  Description:
#    The meaning turn's record splits the changed rows (joined, left,
#    moved) of webs that stood before by how far their strength sits from
#    the vigilance, so churn near the cut can be told from churn far above it.
#  User intention (Muse 3869, 2026-12-16, BUILD_LOG 3010): "One split of
#    the changed rows by distance from the cut tells you which world you
#    are in."
# ============================================================================
from __future__ import annotations


def test_bands_by_distance_from_the_cut_and_new_ids_left_out():
    """Intention: joined/moved use the new strength, left uses the old; 1.0 is its own band; new ids skipped."""
    from warp2.webs.meaning_webs import ChurnByCut
    churn = ChurnByCut(0.6)
    stand = {"a": 1.0, "b": 0.62, "c": 0.9, "d": 0.7}
    held = {"a": 1.0, "b": 0.7, "c": 0.9, "e": 0.61, "f": 1.0}
    churn.add(True, stand, held)
    churn.add(False, {}, {"x": 0.61, "y": 1.0})
    got = churn.as_dict()
    assert got["vigilance"] == 0.6
    assert got["joined"] == {"near": 1, "mid": 0, "far": 0, "full": 1}
    assert got["moved"] == {"near": 0, "mid": 1, "far": 0, "full": 0}
    assert got["left"] == {"near": 0, "mid": 1, "far": 0, "full": 0}


def test_the_turn_record_carries_churn_by_cut(tmp_path, monkeypatch):
    """Intention: a real meaning turn files the split; a turn with nothing changed files all zeros."""
    from warp2.webs import home, meaning_webs, settings
    state = tmp_path / "state"
    con = home.db(state)
    with con:
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)",
                        [(f"thing:{i}", "tag:a") for i in range(12)] + [(f"thing:{i}", "tag:b") for i in range(0, 12, 2)])
    con.close()
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    meaning_webs.write(state)
    again = meaning_webs.write(state)["churn_by_cut"]
    assert again["vigilance"] == 0.9
    assert all(n == 0 for kind in ("joined", "left", "moved") for n in again[kind].values())
