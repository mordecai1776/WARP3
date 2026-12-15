# WARP3/warp2/webs/tests/test_each_new_meaning_web_says_what_it_is.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_each_new_meaning_web_says_what_it_is.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/new_web_split.py, warp2/webs/home.py.
#  Description:
#    A meaning-webs turn says, for each web new this turn, whether it is a
#    finer cut of an old web, a wider one, a join of old webs, or holds new
#    tags; how many things no old web held; and how many of last turn's new
#    webs were found again (BUILD_LOG 2953, Muse 3778).
#  User intention (Andrew, 2026-12-13): concepts "form trees that funnel
#    into bigger concepts" - whether the webs grow by new meaning or by finer
#    cuts is shown by the record, not guessed.
# ============================================================================
from __future__ import annotations

import json


def _terms(state, rows):
    from warp2.webs.home import db
    con = db(state)
    with con:
        con.execute("DELETE FROM term")
        con.executemany("INSERT INTO term VALUES (?, ?)", rows)
    con.close()


def test_the_kinds_of_new_web():
    """Intention: each kind is told from the tags alone."""
    from warp2.webs.new_web_split import NewWebSplit
    judge = NewWebSplit(["a, b", "c, d"])
    kinds = {x["name"]: x["kind"] for x in judge.judge(["a, b", "a, b, z", "a", "a, c", "a, q", "q, r"])}
    assert kinds == {"a, b, z": "narrower", "a": "wider", "a, c": "joins", "a, q": "some_new_tags",
                     "q, r": "all_new_tags"}
    near = {x["name"]: (x["nearest"], x["shared_tags"]) for x in judge.judge(["a, b, z"])}
    assert near == {"a, b, z": ("a, b", 2)}


def test_a_meaning_turn_files_its_new_webs_and_which_came_back(tmp_path):
    """Intention: the first turn's webs are all new; a second turn with one more tag set says it is a finer cut,
    counts the things no old web held, and that last turn's new webs were found again."""
    from warp2.webs import meaning_webs
    state = tmp_path / "state"
    rows = [(f"s{i}", "kind:a") for i in range(8)]
    _terms(state, rows)
    first = meaning_webs.write(state)["new_webs"]
    assert first["new"] >= 1
    assert first["last_turns_new"] == 0
    _terms(state, rows + [(f"s{i}", "kind:b") for i in range(4)] + [("t0", "kind:a"), ("t0", "kind:b")])
    second = meaning_webs.write(state)["new_webs"]
    assert second["old_from"] == "the kept file"
    assert second["new"] == 1 and second["narrower"] == 1
    assert second["last_turns_new"] == first["new"] and second["last_turns_new_found_again"] == first["new"]
    assert second["things_no_old_web_held"] == 1  # t0 is new to the KG; s0-s3 were in web "a" already
    kept = json.loads((state / "webs" / "meaning_new_webs.json").read_text(encoding="utf-8"))
    assert kept["new"][0]["name"] == "a, b" and kept["new"][0]["nearest"] == "a"
    assert sorted(kept["names"]) == ["a", "a, b"]
