# WARP3/warp2/progress/tests/test_what_a_thing_learned_costs_is_read_from_the_record.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/tests/
#              test_what_a_thing_learned_costs_is_read_from_the_record.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/progress/per_thing.py.
#  Description:
#    THE SECONDS ONE THING LEARNED COSTS, step by step, read from the record
#    the steps already keep - no new measuring. A step that does not say how
#    much it learned is left out rather than guessed at. Worst first, because
#    the worst row is the best thing to fix.
#  User intention (Andrew, 2026-11-30 16:25): "get it all done" - counting what
#    a thing learned costs was one of the ways to improve things, since
#    whatever the learning rate is, it is multiplied by this.
# ============================================================================
"""What a thing learned costs each step, read from the record."""
import json

from warp2.progress import per_thing


def _record(state, rows):
    """Intention: a record with these entries, as the journal keeps them."""
    path = state / "journals" / "continuous.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as out:
        out.write(json.dumps({"verb": "a first line the tail may cut", "seconds": 1, "value": {"taught": 1}}) + "\n")
        for row in rows:
            out.write(json.dumps(row) + "\n")


def test_a_step_that_says_what_it_learned_is_counted(tmp_path):
    _record(tmp_path, [
        {"verb": "learn_sounds", "seconds": 700.0, "value": {"taught": 1}},
        {"verb": "learn_sounds", "seconds": 500.0, "value": {"taught": 1}},
        {"verb": "train_eye", "seconds": 1000.0, "value": {"trained_examples": 20}},
    ])
    rows = {row["verb"]: row for row in per_thing.rows(tmp_path)}
    assert rows["learn_sounds"]["turns"] == 2 and rows["learn_sounds"]["seconds_a_thing"] == 600.0
    assert rows["train_eye"]["things_a_turn"] == 20.0 and rows["train_eye"]["seconds_a_thing"] == 50.0
    # worst first, so the row to fix is at the top
    assert [row["verb"] for row in per_thing.rows(tmp_path)][0] == "learn_sounds"


def test_a_step_that_says_nothing_of_what_it_learned_is_left_out(tmp_path):
    _record(tmp_path, [
        {"verb": "a step with no count", "seconds": 90.0, "value": {"did": "something"}},
        {"verb": "a step with no seconds", "seconds": 0, "value": {"taught": 3}},
        {"verb": "a step with no words at all", "seconds": 5.0},
    ])
    assert per_thing.rows(tmp_path) == []
    assert per_thing.said(tmp_path).startswith("seconds a thing | step")


def test_a_count_in_a_list_or_a_table_is_read_as_how_many(tmp_path):
    _record(tmp_path, [
        {"verb": "by a list", "seconds": 10.0, "value": {"taught": [{"tag": "a"}, {"tag": "b"}]}},
        {"verb": "by a table", "seconds": 12.0, "value": {"read": {"from_files": 2, "from_small": 4}}},
    ])
    rows = {row["verb"]: row for row in per_thing.rows(tmp_path)}
    assert rows["by a list"]["things_a_turn"] == 2.0
    assert rows["by a table"]["things_a_turn"] == 6.0


def test_no_record_at_all_says_nothing(tmp_path):
    assert per_thing.rows(tmp_path) == []
