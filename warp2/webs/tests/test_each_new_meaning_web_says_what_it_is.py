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


# Intention: put exactly these term rows in the made-up web home, clearing any before.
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


def test_a_new_web_says_when_its_tags_may_fold_two_prefixes():
    """Intention (BUILD_LOG 2955, Muse 3781): a tag held under two prefixes this turn, or shown twice in a name,
    marks the new web as a possible prefix pair, and the counts say how many, by kind."""
    from warp2.webs.new_web_split import NewWebRecord, forms_of, split
    forms = forms_of([{"kind:a", "kind:b"}, {"kind:a", "place:b"}, {"kind:q", "kind:r"}, {"kind:z", "size:z"}])
    assert forms["b"] == {"kind:b", "place:b"}

    # Intention: a record that keeps in memory what it was handed, so the test can read it back.
    class _Record(NewWebRecord):
        # Intention: start as if one name ('a') was already kept and nothing is new.
        def __init__(self):
            self.kept = {"new": [], "names": ["a"]}

        # Intention: hold the lines handed in, so the test can check what each new web says it is.
        def keep(self, lines, counts, names):
            self.lines = lines

    record = _Record()
    counts = split(record, [], ["a", "a, b", "q, r", "z, z"], lambda names: 0, forms)
    flags = {x["name"]: x["prefix_collision"] for x in record.lines}
    assert flags == {"a, b": True, "q, r": False, "z, z": True}
    assert counts["possible_prefix_collisions"] == 2
    assert counts["possible_prefix_collisions_by_kind"]["narrower"] == 1


def test_a_meaning_turn_counts_possible_prefix_pairs(tmp_path):
    """Intention: the meaning turn passes its whole tags, so the record always carries the count."""
    from warp2.webs import meaning_webs
    state = tmp_path / "state"
    _terms(state, [(f"s{i}", "kind:a") for i in range(8)])
    got = meaning_webs.write(state)["new_webs"]
    assert got["possible_prefix_collisions"] == 0


def test_each_kind_files_marked_and_unmarked_side_by_side():
    """Intention (BUILD_LOG 2957, Muse 3784): per kind, new, marked and unmarked on the face, a range low..high,
    and a kind with more marked than unmarked is not trusted as a number."""
    from warp2.webs.new_web_split import kind_ranges
    lines = [{"kind": "joins", "prefix_collision": True}, {"kind": "joins", "prefix_collision": True},
             {"kind": "joins", "prefix_collision": False}, {"kind": "narrower", "prefix_collision": False}]
    got = kind_ranges(lines)
    assert got["joins"] == {"new": 3, "marked": 2, "unmarked": 1, "low": 1, "high": 3, "number_trusted": False}
    assert got["narrower"]["number_trusted"] is True and got["narrower"]["low"] == 1
    assert got["wider"] == {"new": 0, "marked": 0, "unmarked": 0, "low": 0, "high": 0, "number_trusted": True}


def test_a_meaning_turn_files_the_kind_ranges(tmp_path):
    """Intention: the meaning turn's record carries the per-kind ranges."""
    from warp2.webs import meaning_webs
    state = tmp_path / "state"
    _terms(state, [(f"s{i}", "kind:a") for i in range(8)])
    got = meaning_webs.write(state)["new_webs"]
    assert set(got["by_kind_range"]) == {"narrower", "wider", "joins", "some_new_tags", "all_new_tags"}
