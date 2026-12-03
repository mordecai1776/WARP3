# WARP3/warp2/webs/tests/test_an_unchanged_web_under_a_new_id_is_counted.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_an_unchanged_web_under_a_new_id_is_counted.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py, warp2/webs/settings.py.
#  Description:
#    The meaning turn's record counts, apart from every other new id, the webs
#    whose exact member set stood before under another id ("cause 1"), so a
#    web that only changed its name is told from one that changed its members.
#  User intention (muse-1257 / claude-349, 2026-11-05): if cause 1 is proven,
#    match on the exact member set; first it must be seen, not guessed.
# ============================================================================
from __future__ import annotations


def test_only_an_unchanged_member_set_under_a_new_id_is_counted():
    """Intention: same set, new id -> counted; changed set, new id -> not; same set, same id -> not."""
    from warp2.webs.meaning_webs import RewriteReasons
    standing = {"meaning:a": {"x": 1.0, "y": 1.0}, "meaning:b": {"p": 1.0, "q": 0.5}}
    why = RewriteReasons(RewriteReasons.prints_of(standing))
    why.add(False, {}, {"x": 1.0, "y": 0.75})
    why.add(False, {}, {"x": 1.0, "z": 1.0})
    why.add(True, standing["meaning:b"], {"p": 1.0, "q": 1.0})
    got = why.as_dict()
    assert got["webs_under_new_id"] == 2
    assert got["same_members_new_id"] == 1


def test_a_real_turn_says_how_many_kept_their_members_under_a_new_id(tmp_path, monkeypatch):
    """Intention: the count is in every meaning turn's record; with nothing standing it is 0."""
    from warp2.webs import home, meaning_webs, settings
    state = tmp_path / "state"
    con = home.db(state)
    with con:
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)",
                        [(f"thing:{i}", "tag:a") for i in range(10)] + [(f"thing:{i}", "tag:b") for i in range(5)])
    con.close()
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    first = meaning_webs.write(state)
    assert first["why_rewritten"]["same_members_new_id"] == 0
    second = meaning_webs.write(state)
    assert second["members_rewritten"] == 0 and second["why_rewritten"]["same_members_new_id"] == 0
