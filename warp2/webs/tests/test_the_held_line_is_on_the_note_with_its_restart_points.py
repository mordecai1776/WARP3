# WARP3/warp2/webs/tests/test_the_held_line_is_on_the_note_with_its_restart_points.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_the_held_line_is_on_the_note_with_its_restart_points.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/webs/new_web_split.py, warp2/webs/meaning_webs.py,
#              warp2/work/side/assemble_webs.py.
#  Description:
#    The held line is printed on the turn's note a person reads, and each
#    across-restart reading is kept as its own point with its base; base 0
#    is a named gap ("not measurable"), never a zero; no slope is drawn
#    (BUILD_LOG 2965, Muse 3796).
#  User intention (Andrew, 2026-12-13): concepts "form trees that funnel
#    into bigger concepts" - whether the webs grow is shown by the record,
#    not guessed.
# ============================================================================
from __future__ import annotations

import json


def test_a_point_carries_its_base_and_a_zero_base_is_a_named_gap(tmp_path):
    """Intention: found-again with its base and wait; base 0 files "not measurable", not found_again 0."""
    from warp2.webs.new_web_split import POINTS, add_point, points_line
    assert points_line(tmp_path) == ""
    add_point(tmp_path, {"at": "2026-12-15T08:00:00Z"}, 40, 3, now=1797325200.0)
    add_point(tmp_path, {"at": "2026-12-15T09:00:00Z"}, 0, 0, now=1797328800.0)
    rows = [json.loads(r) for r in (tmp_path / "webs" / POINTS).read_text(encoding="utf-8").splitlines()]
    assert rows[0]["base"] == 40 and rows[0]["found_again"] == 3 and rows[0]["waited_seconds"] is not None
    assert rows[1]["reading"] == "not measurable" and "found_again" not in rows[1]
    assert points_line(tmp_path) == "across-restart points (2 so far, newest last): 3 of 40, not measurable"


def test_the_assemble_note_carries_the_held_line(tmp_path):
    """Intention: the line the turn tells in the thread ends with the held line and the points."""
    from warp2.webs.new_web_split import add_point
    from warp2.work.side.assemble_webs import held_note
    said = {"meaning": {"new_webs": {"held_line": "held next turn: 3 of 40 (across a restart)"}}}
    assert held_note(said, tmp_path) == " Meaning webs held next turn: 3 of 40 (across a restart)."
    add_point(tmp_path, {"at": "2026-12-15T08:00:00Z"}, 40, 3)
    assert held_note(said, tmp_path).endswith("; across-restart points (1 so far, newest last): 3 of 40.")
    assert held_note({}, tmp_path) == ""


def test_a_meaning_turn_across_a_restart_files_one_point(tmp_path):
    """Intention: a kept file from another sitting makes one point; a same-sitting turn makes none."""
    from warp2.webs import meaning_webs, new_web_split
    from warp2.webs.home import db
    state = tmp_path / "state"
    con = db(state)
    with con:
        con.execute("DELETE FROM term")
        con.executemany("INSERT INTO term VALUES (?, ?)", [(f"s{i}", "kind:a") for i in range(8)])
    con.close()
    meaning_webs.write(state)
    points = state / "webs" / new_web_split.POINTS
    meaning_webs.write(state)
    assert not points.exists()
    path = state / "webs" / new_web_split.FILE
    kept = json.loads(path.read_text(encoding="utf-8"))
    kept["sitting"] = "1@an-earlier-sitting"
    path.write_text(json.dumps(kept), encoding="utf-8")
    third = meaning_webs.write(state)["new_webs"]
    assert third["crossed_restart"] == "across a restart"
    assert len(points.read_text(encoding="utf-8").splitlines()) == 1
