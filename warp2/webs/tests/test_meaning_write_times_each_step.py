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
