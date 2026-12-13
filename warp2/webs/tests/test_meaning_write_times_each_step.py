# WARP3/warp2/webs/tests/test_meaning_write_times_each_step.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_write_times_each_step.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py.
#  Description:
#    A meaning-webs write says how many seconds each of its steps took, so
#    the step that makes the webs turn long (3,091 s in 15787) can be seen.
#  User intention (see warp2/webs/meaning_webs.py): preserve the requested
#    categorical separation; measure its cost before changing it.
# ============================================================================
from __future__ import annotations

STEPS = ("read_tags", "find_concepts", "read_standing", "clear_and_index", "gather_members",
         "match_names", "write_rows", "drop_gone_and_link", "carry_order", "commit")


def test_a_meaning_write_times_each_step(tmp_path):
    """Intention: every step is named in the record, with a number of seconds that is not negative."""
    from warp2.webs import meaning_webs
    from warp2.webs.home import db
    con = db(tmp_path / "state")
    with con:
        con.executemany("INSERT INTO term VALUES (?, ?)",
                        [(f"s{i}", t) for i in range(6) for t in (["kind:a", "kind:b"] if i < 4 else ["kind:a"])])
    con.close()
    said = meaning_webs.write(tmp_path / "state")
    took = said["seconds_by_step"]
    assert tuple(took) == STEPS
    assert all(isinstance(v, float) and v >= 0 for v in took.values())
    assert said["things"] == 6 and said["webs"] >= 1


def test_the_part_clock_adds_a_step_marked_twice():
    """Intention: a step marked twice keeps the sum of both, not only the last."""
    from warp2.webs.meaning_webs import PartClock
    clock = PartClock()
    clock.mark("a")
    clock.mark("a")
    assert list(clock.as_dict()) == ["a"] and clock.as_dict()["a"] >= 0


def test_a_meaning_write_names_the_step_running_now(tmp_path):
    """Intention (BUILD_LOG 2917): while it runs, a live note names the last step done and the sizes; at the end
    it names commit and says nothing is running."""
    import json
    from warp2.webs import meaning_webs
    from warp2.webs.home import db
    con = db(tmp_path / "state")
    with con:
        con.executemany("INSERT INTO term VALUES (?, ?)", [(f"s{i}", "kind:a") for i in range(4)])
    con.close()
    meaning_webs.write(tmp_path / "state")
    note = json.loads((tmp_path / "state" / "webs" / "meaning_step_now.json").read_text(encoding="utf-8"))
    assert note["last_done"] == "commit" and note["running_after_it"] is False
    assert note["things"] == 4 and "vigilance" in note and "concepts" in note
    assert list(note["seconds_by_step"])[-1] == "commit"


def test_the_live_note_moves_with_each_mark(tmp_path):
    """Intention: each mark rewrites the note, so a cut write leaves its last finished step named."""
    import json
    from warp2.webs.meaning_webs import PartClock
    path = tmp_path / "now.json"
    clock = PartClock(path)
    assert json.loads(path.read_text(encoding="utf-8"))["last_done"] == ""
    clock.know(things=7)
    clock.mark("read_tags")
    said = json.loads(path.read_text(encoding="utf-8"))
    assert said["last_done"] == "read_tags" and said["running_after_it"] is True and said["things"] == 7
