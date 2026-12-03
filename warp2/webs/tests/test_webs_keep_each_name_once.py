# WARP3/warp2/webs/tests/test_webs_keep_each_name_once.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_webs_keep_each_name_once.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/order.py, warp2/webs/home.py.
#  Description:
#    The webs turn holds one string per tag and per subject, however many
#    rows name it (sqlite hands back a new str for every row; the turn took
#    the runner to 12.5 GB private on 2026-11-01), and a meaning-webs write
#    still runs end to end.
#  User intention (see warp2/webs/meaning_webs.py): preserve the requested
#    categorical separation while avoiding repeated allocation of its names.
# ============================================================================
from __future__ import annotations


def test_each_name_is_one_string(tmp_path):
    """Intention: the same tag on two things, and the same subject in two webs, is one object."""
    from warp2.webs import order
    from warp2.webs.home import db
    from warp2.webs.meaning_webs import MEANING, context
    con = db(tmp_path / "state")
    with con:
        con.executemany("INSERT INTO term VALUES (?, ?)",
                        [("thing-" + "a" * 40, "kind:" + "x" * 40), ("thing-" + "b" * 40, "kind:" + "x" * 40)])
        for wid in ("w1", "w2"):
            con.execute("INSERT OR REPLACE INTO web (id, kind) VALUES (?, ?)", (wid, MEANING))
            con.execute("INSERT INTO member VALUES (?, ?, ?)", (wid, "thing-" + "a" * 40, 1.0))
    things = context(con)
    tags = [next(iter(t)) for t in things.values()]
    assert tags[0] == tags[1] and tags[0] is tags[1]
    members = order.members_of(con, MEANING)
    assert next(iter(members["w1"])) is next(iter(members["w2"]))
    con.close()


def test_meaning_write_still_runs(tmp_path):
    """Intention: freeing what was written before the record is carried changes nothing that is returned."""
    from warp2.webs import meaning_webs
    from warp2.webs.home import db
    con = db(tmp_path / "state")
    with con:
        con.executemany("INSERT INTO term VALUES (?, ?)",
                        [(f"s{i}", t) for i in range(6) for t in (["kind:a", "kind:b"] if i < 4 else ["kind:a"])])
    con.close()
    said = meaning_webs.write(tmp_path / "state")
    assert said["things"] == 6 and said["webs"] >= 1
    again = meaning_webs.write(tmp_path / "state")
    assert again["webs"] == said["webs"] and again["members_rewritten"] == 0
