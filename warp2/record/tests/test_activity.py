# WARP3/warp2/record/tests/test_activity.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_activity.py
#  Used by   : pytest.
#  Uses      : warp2/record/activity.py, warp2/record/journal.py.
#  Description:
#    Holds the projection to being a projection — losing it loses nothing — and
#    to saying the two things WARP's record showed and nobody read.
#  User intention (Andrew, 2026-08-09):
#    "WARP must constantly add what it has done to a KG log that models can
#    use." Its version projected 259 MB into 89 MB with zero errors, showed
#    that `source_work` stalled 79.2% of the time, and the tree ran on for five
#    more weeks.
# ============================================================================
from __future__ import annotations

from warp2.record.activity import Activity, OK, STALLED
from warp2.record.journal import Journal


def _lane(tmp_path, entries):
    lane = Journal(tmp_path / "journals" / "run.jsonl")
    for entry in entries:
        lane.append(entry)
    return lane


def test_the_record_becomes_answerable(tmp_path):
    """Intention: WARP3's record is honest and append-only and there was no way
    to ask it a question."""
    lane = _lane(tmp_path, [{"verb": "do_work", "target": "a.py", "outcome": "ok"},
                            {"verb": "do_work", "target": "b.py", "outcome": "ok"}])
    seen = Activity(tmp_path / "state")
    taken = seen.take_in(lane, "run")
    assert taken["added"] == 2
    assert seen.count(verb="do_work") == 2
    assert seen.recent(1)[0]["target"] == "b.py"


def test_the_same_entry_read_twice_is_stored_once(tmp_path):
    """Intention: a cursor per lane so a crash resumes rather than re-reads, and
    the entry's own hash as the key so idempotence is a property of the data
    rather than a promise by a method."""
    lane = _lane(tmp_path, [{"verb": "a", "outcome": "ok"} for _ in range(5)])
    seen = Activity(tmp_path / "state")
    assert seen.take_in(lane, "run")["added"] == 5
    assert seen.take_in(lane, "run")["added"] == 0
    assert seen.count() == 5

    lane.append({"verb": "b", "outcome": "ok"})
    assert seen.take_in(lane, "run")["added"] == 1
    assert seen.count() == 6


def test_losing_it_loses_nothing(tmp_path):
    """Intention: THIS IS THE TEST OF WHETHER IT IS A PROJECTION. If throwing it
    away lost anything it was a second record, and then there are two."""
    lane = _lane(tmp_path, [{"verb": "a", "outcome": "ok"} for _ in range(4)])
    seen = Activity(tmp_path / "state")
    seen.take_in(lane, "run")
    before = seen.report()

    seen.forget()
    assert seen.count() == 0 and seen.through("run") == -1
    seen.take_in(lane, "run")
    assert seen.report()["events"] == before["events"]


def test_a_stall_is_neither_a_failure_nor_a_success(tmp_path):
    """Intention: WARP's record said "not finished, not failed" in those words,
    and keeping the third outcome is the ONLY reason its 79% was ever visible
    rather than averaged into ok."""
    lane = _lane(tmp_path, [{"verb": "a", "outcome": "ok"},
                            {"verb": "a", "outcome": "stalled"},
                            {"verb": "a", "outcome": "timed_out"},
                            {"verb": "a", "outcome": "refused"}])
    seen = Activity(tmp_path / "state")
    seen.take_in(lane, "run")
    assert seen.count(outcome=STALLED) == 2      # stalled and timed_out
    assert seen.count(outcome=OK) == 1
    assert seen.count(outcome="failed") == 1


def test_it_names_the_verb_the_average_was_hiding(tmp_path):
    """Intention: WARP's 17.8% overall rate hid `source_work` at 79.2% and
    `execute_work` at 89.3%. AN AVERAGE THAT HIDES ITS OWN WORST CASE IS A
    NUMBER THAT PREVENTED THE FINDING."""
    entries = [{"verb": "quiet", "outcome": "ok"} for _ in range(40)]
    entries += [{"verb": "hangs", "outcome": "stalled"} for _ in range(8)]
    entries += [{"verb": "hangs", "outcome": "ok"} for _ in range(2)]
    seen = Activity(tmp_path / "state")
    seen.take_in(_lane(tmp_path, entries), "run")

    report = seen.report()
    assert report["stall_rate"] < 0.2            # the average looks survivable
    named = [row["verb"] for row in report["out_of_line"]]
    assert named == ["hangs"]
    assert report["out_of_line"][0]["stall_rate"] == 0.8
    assert "far worse than the rest" in report["says"]


def test_a_score_that_is_nearly_always_the_same_is_called_a_formality(tmp_path):
    """Intention: WARP recorded 45,533 scores taking 12 distinct values with
    80.4% of them exactly 1000 — and the stall that named a hung function
    carried a score of 1000 too. Nothing in WARP ever said so."""
    entries = [{"verb": "a", "outcome": "ok", "score": 1000} for _ in range(9)]
    entries += [{"verb": "a", "outcome": "stalled", "score": 1000}]
    seen = Activity(tmp_path / "state")
    seen.take_in(_lane(tmp_path, entries), "run")

    scores = seen.scores()
    assert scores["a_formality"] is True
    assert scores["share_at_ceiling"] == 1.0
    assert "NOT A JUDGEMENT" in scores["says"]


def test_a_score_that_varies_is_left_alone(tmp_path):
    """Intention: the alarm must not fire on a healthy measure, or the next
    real one is ignored."""
    entries = [{"verb": "a", "outcome": "ok", "score": 100 * (index % 9) + 50}
               for index in range(40)]
    seen = Activity(tmp_path / "state")
    seen.take_in(_lane(tmp_path, entries), "run")
    assert seen.scores()["a_formality"] is False
    assert "FORMALITY" not in seen.scores()["says"]


def test_an_empty_record_says_so_rather_than_reporting_health(tmp_path):
    seen = Activity(tmp_path / "state")
    assert seen.report()["says"] == "nothing has been recorded yet"
    assert seen.scores()["a_formality"] is False
    assert seen.stalling() == []


def test_a_score_that_says_where_it_came_from_is_not_a_formality(tmp_path):
    """Intention: ROW 7.25's answer is not to make the number wiggle. It is to
    derive it from evidence where evidence exists and LABEL the rest
    unmeasured. A tree at the start of its life legitimately has few
    measurements; what it must not have is few measurements that look like
    many."""
    entries = [{"verb": "a", "outcome": "ok", "score": 1000,
                "basis": "the share of this kind that closed"} for _ in range(9)]
    entries += [{"verb": "a", "outcome": "ok", "score": 1000, "basis": "unmeasured"}]
    seen = Activity(tmp_path / "state")
    seen.take_in(_lane(tmp_path, entries), "run")

    scores = seen.scores()
    assert scores["share_at_ceiling"] == 1.0     # every one at the ceiling
    assert scores["share_measured"] == 0.9       # and nine of ten measured
    assert scores["a_formality"] is False
    assert "90.0% from a measurement" in scores["says"]


def test_constants_wearing_a_score_are_still_called_a_formality(tmp_path):
    """Intention: the alarm must still fire on what WARP actually had — a
    number that is nearly always the same and comes from nowhere."""
    entries = [{"verb": "a", "outcome": "ok", "score": 1000, "basis": "unmeasured"}
               for _ in range(9)]
    entries += [{"verb": "a", "outcome": "stalled", "score": 1000}]
    seen = Activity(tmp_path / "state")
    seen.take_in(_lane(tmp_path, entries), "run")
    assert seen.scores()["a_formality"] is True
    assert seen.scores()["share_measured"] == 0.0
