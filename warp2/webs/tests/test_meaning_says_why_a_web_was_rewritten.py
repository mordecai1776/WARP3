# WARP3/warp2/webs/tests/test_meaning_says_why_a_web_was_rewritten.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_says_why_a_web_was_rewritten.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py, warp2/webs/settings.py.
#  Description:
#    The meaning turn's record says why each web that was not kept whole was
#    rewritten: a new id, members that joined or left, or strengths that moved.
#  User intention (muse-1253, 2026-11-05): "log why in one line in the run
#    record ... Then the cause is seen, not guessed."
# ============================================================================
from __future__ import annotations


def _tags(state, rows):
    """Intention: the given (thing, tag) rows put into the webs database."""
    from warp2.webs import home
    con = home.db(state)
    with con:
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)", rows)
    con.close()


def test_the_record_says_why_webs_were_rewritten(tmp_path, monkeypatch):
    """Intention: first run - every web is new; a thing gaining a tag - members joined, no new ids; same tags - nothing."""
    from warp2.webs import meaning_webs, settings
    state = tmp_path / "state"
    rows = [(f"thing:{i}", "tag:a") for i in range(12)] + [(f"thing:{i}", "tag:b") for i in range(0, 12, 2)]
    _tags(state, rows)
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    first = meaning_webs.write(state)
    why = first["why_rewritten"]
    assert why["webs_under_new_id"] == first["members_rewritten"] >= 1
    assert why["rows_joined"] == first["member_rows_written"] and why["rows_left"] == 0
    assert first["vigilance"] == 0.9
    _tags(state, [("thing:12", "tag:a")])
    second = meaning_webs.write(state)
    why = second["why_rewritten"]
    assert why["webs_under_new_id"] == 0 and why["rows_joined"] >= 1
    assert why["rows_strength_moved"] == 0 and why["largest_strength_move"] == 0.0
    third = meaning_webs.write(state)
    assert third["members_rewritten"] == 0 and third["why_rewritten"]["rows_joined"] == 0


def test_a_moved_strength_is_counted_with_its_size():
    """Intention: a member whose strength changed is counted, and the largest change is kept."""
    from warp2.webs.meaning_webs import RewriteReasons
    why = RewriteReasons()
    why.add(True, {"x": 0.5, "y": 1.0, "z": 1.0}, {"x": 0.75, "y": 1.0, "w": 1.0})
    assert why.as_dict() == {"webs_under_new_id": 0, "rows_joined": 1, "rows_left": 1,
                             "rows_strength_moved": 1, "largest_strength_move": 0.25, "same_members_new_id": 0}
