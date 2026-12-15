# WARP3/warp2/webs/tests/test_the_held_count_says_if_it_crossed_a_restart.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_the_held_count_says_if_it_crossed_a_restart.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/webs/new_web_split.py, warp2/webs/meaning_webs.py.
#  Description:
#    The "found again" count of last turn's new webs says whether the kept
#    list came from this sitting or an earlier one, so in-sitting and
#    across-restart holds are two lines, never pooled; a zero with no base
#    is "not measurable this pass" (BUILD_LOG 2964, Muse 3791/3793).
#  User intention (Andrew, 2026-12-13): concepts "form trees that funnel
#    into bigger concepts" - whether the webs grow is shown by the record,
#    not guessed.
# ============================================================================
from __future__ import annotations

import json


def test_the_crossing_is_told_from_the_kept_file():
    """Intention: no file, this sitting, an earlier sitting, and an old file that does not name its sitting."""
    from warp2.webs.new_web_split import crossing
    opened = 1_800_000_000.0
    assert crossing(None, "1@x", opened) == "none"
    assert crossing({"sitting": "1@x", "at": "2027-01-15T08:00:00Z"}, "1@x", opened) == "same sitting"
    assert crossing({"sitting": "9@y", "at": "2027-01-15T08:00:00Z"}, "1@x", opened) == "across a restart"
    assert crossing({"at": "2020-01-01T00:00:00Z"}, "1@x", opened) == "across a restart"
    assert crossing({"at": "2030-01-01T00:00:00Z"}, "1@x", opened) == "crossing unknown"
    assert crossing({}, "1@x", opened) == "crossing unknown"


def test_the_held_line_needs_its_base():
    """Intention: a zero with no base is not a reading; otherwise the line names its crossing."""
    from warp2.webs.new_web_split import held_line
    assert held_line("none", 0, 0) == "held next turn: not measurable this pass"
    assert held_line("same sitting", 0, 0) == "held next turn: not measurable this pass"
    assert held_line("same sitting", 40, 0) == "held next turn: 0 of 40 (in this sitting)"
    assert held_line("across a restart", 40, 3) == "held next turn: 3 of 40 (across a restart)"
    assert held_line("crossing unknown", 5, 5) == "held next turn: 5 of 5 (crossing unknown)"


def test_a_meaning_turn_files_its_sitting_and_its_crossing(tmp_path):
    """Intention: the kept file names its sitting; a second turn in the same sitting says so, and a kept file from
    another sitting is read as across a restart."""
    from warp2.webs import meaning_webs, new_web_split
    from warp2.webs.home import db
    state = tmp_path / "state"
    con = db(state)
    with con:
        con.execute("DELETE FROM term")
        con.executemany("INSERT INTO term VALUES (?, ?)", [(f"s{i}", "kind:a") for i in range(8)])
    con.close()
    first = meaning_webs.write(state)["new_webs"]
    assert first["crossed_restart"] == "none"
    assert first["held_line"] == "held next turn: not measurable this pass"
    path = state / "webs" / "meaning_new_webs.json"
    kept = json.loads(path.read_text(encoding="utf-8"))
    assert kept["sitting"] == new_web_split.SITTING
    second = meaning_webs.write(state)["new_webs"]
    assert second["crossed_restart"] == "same sitting"
    assert second["held_line"] == f"held next turn: {first['new']} of {first['new']} (in this sitting)"
    kept = json.loads(path.read_text(encoding="utf-8"))
    kept["sitting"] = "1@an-earlier-sitting"
    path.write_text(json.dumps(kept), encoding="utf-8")
    third = meaning_webs.write(state)["new_webs"]
    assert third["crossed_restart"] == "across a restart"
