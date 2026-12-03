# WARP3/warp2/webs/tests/test_a_batched_catch_up_takes_the_same_rows.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_a_batched_catch_up_takes_the_same_rows.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/webs/eat_old.py, warp2/webs/home.py.
#  Description:
#    The catch-up now takes things in 500 at a time (`_take_batch`, an edit
#    made 2026-11-20 22:48 UTC with no test and no BUILD_LOG entry). Its own
#    note says it makes the SAME rows as taking each thing alone (`take`).
#    This holds it to that: same members, same strengths, the old rows of a
#    thing cleared, a thing set apart kept out, the web's own tags never
#    made members, an empty count skipped.
#  User intention (Andrew, 2026-10-16): Claude may change the code on its own
#    to get everything in working order; every change gets a test.
#    BUILD_LOG 2155.
# ============================================================================
from __future__ import annotations


ITEMS = [
    ("thing:a", {"code": 3, "people": 1}),
    ("thing:b", {"code": 2, "rules": 2}),
    ("thing:c", {"rules": 0, "people": 5}),
    ("tag:web=code", {"code": 9}),
]
APART = {("rules", "thing:b")}


def _members(tmp_path, name: str, batched: bool) -> list:
    """Intention: the member rows one way of taking-in leaves, from the same start."""
    from warp2.webs import eat_old
    from warp2.webs.home import db
    con = db(tmp_path / name)
    with con:
        # Intention: an old row of thing:a that the new taking must clear.
        con.execute("INSERT OR REPLACE INTO member VALUES (?, ?, ?)", (eat_old.web_id("gone"), "thing:a", 1.0))
        if batched:
            eat_old._take_batch(con, None, ITEMS, APART)
        else:
            for subject, webs in ITEMS:
                eat_old.take(con, None, subject, webs, apart_all=APART)
    rows = sorted((w, s, round(x, 9)) for w, s, x in con.execute("SELECT web, subject, strength FROM member"))
    con.close()
    return rows


def test_taking_in_a_batch_leaves_the_same_rows_as_one_at_a_time(tmp_path):
    """Intention: the batch is only faster, never different."""
    assert _members(tmp_path, "batch", True) == _members(tmp_path, "single", False)


def test_the_batch_keeps_the_rules_it_was_given(tmp_path):
    """Intention: what the old taking promised, checked on the batch itself."""
    from warp2.webs import eat_old
    rows = _members(tmp_path, "batch", True)
    subjects = {s for _w, s, _x in rows}
    assert "tag:web=code" not in subjects
    assert (eat_old.web_id("gone"), "thing:a") not in {(w, s) for w, s, _x in rows}
    assert (eat_old.web_id("rules"), "thing:b") not in {(w, s) for w, s, _x in rows}
    assert (eat_old.web_id("rules"), "thing:c") not in {(w, s) for w, s, _x in rows}
    strengths = {(w, s): x for w, s, x in rows}
    assert strengths[(eat_old.web_id("code"), "thing:a")] == 0.75
    assert strengths[(eat_old.web_id("people"), "thing:c")] == 1.0
