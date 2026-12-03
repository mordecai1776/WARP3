# WARP3/warp2/store/tests/test_the_learned_measure.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_learned_measure.py
#  Used by   : pytest.
#  Uses      : warp2/store/learned.py, warp2/store/store.py.
#  Description:
#    Holds the learned measure to the three things WARP's got wrong: it wrote
#    nothing, it had two definitions of mastery, and its decay rate was never
#    read by anything.
#  User intention (Andrew, 2026-07-12):
#    "Each tag should have a learned tag for each model to note how much that
#    model has learned that tag ... and be able to test them after training."
# ============================================================================
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from warp2.store.learned import Learned, MASTERY_SCORE, MASTERY_STREAK
from warp2.store.store import Store


def _learned(tmp_path):
    return Learned(Store(tmp_path / "state"))


def _later(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def test_a_model_starts_knowing_nothing_and_the_reading_lands(tmp_path):
    """Intention: not knowing a thing is a fact, and WARP's measure wrote zero
    records into 681 MB of graph because a name collision dropped every one.
    Here the reading is a fact keyed by (model, tag) and always lands."""
    knows = _learned(tmp_path)
    assert knows.knows("mini", "phrase:shrink guard") == 0
    knows.tested("mini", "phrase:shrink guard", 800)
    assert knows.knows("mini", "phrase:shrink guard") == 400   # half of 800, from 0
    assert knows.report()["rows"][0]["model"] == "mini"


def test_the_score_is_an_average_and_the_streak_is_kept_beside_it(tmp_path):
    """Intention: Smooth — a running average, never a flag, and the streak
    tracked separately rather than standing in for competence."""
    knows = _learned(tmp_path)
    for _ in range(6):
        knows.tested("mini", "tag:a", 1000)
    assert knows.measured("mini", "tag:a") >= int(MASTERY_SCORE)
    assert knows.streak("mini", "tag:a") == 6

    knows.tested("mini", "tag:a", 100)
    assert knows.streak("mini", "tag:a") == 0      # one failure ends the run
    assert knows.measured("mini", "tag:a") < 1000  # but the level only bends


def test_there_is_exactly_one_definition_of_mastery(tmp_path):
    """Intention: WARP answered this in two places with two answers — 800 with
    a streak of 5 in the measure, 900 with a streak of 3 in the policy — and
    which one applied depended on which door a caller came in."""
    knows = _learned(tmp_path)
    for _ in range(8):
        knows.tested("mini", "tag:a", 1000)
    assert knows.knows("mini", "tag:a") >= int(MASTERY_SCORE)
    assert knows.streak("mini", "tag:a") >= int(MASTERY_STREAK)
    assert knows.mastered("mini", "tag:a") is True
    assert knows.gap("mini", "tag:a") == {"score": 0, "streak": 0}


def test_a_high_level_without_the_streak_is_not_mastery(tmp_path):
    """Intention: level and consistency, both. A high average with a fresh
    failure behind it is not mastery, which is why the streak exists."""
    knows = _learned(tmp_path)
    for _ in range(8):
        knows.tested("mini", "tag:a", 1000)
    knows.tested("mini", "tag:a", 0, passed=False)
    assert knows.streak("mini", "tag:a") == 0
    assert knows.mastered("mini", "tag:a") is False
    assert knows.gap("mini", "tag:a")["streak"] == int(MASTERY_STREAK)


def test_the_decay_is_applied_and_not_merely_declared(tmp_path):
    """Intention: WARP's `DECAY_RATE = 0.1` was declared, documented, and read
    by nothing — so every learned score was a claim about the day it was tested
    wearing today's date. A knob nothing reads is a lie about what is
    adjustable."""
    knows = _learned(tmp_path)
    for _ in range(8):
        knows.tested("mini", "tag:a", 1000)
    fresh = knows.knows("mini", "tag:a")
    assert knows.knows("mini", "tag:a", at=_later(7)) < fresh
    assert knows.knows("mini", "tag:a", at=_later(30)) < knows.knows("mini", "tag:a", at=_later(7))
    # And what the test actually said never moves.
    assert knows.measured("mini", "tag:a") == fresh


def test_measured_and_still_worth_are_kept_apart(tmp_path):
    """Intention: collapsing them is how a score becomes unarguable — nobody
    can tell a low reading caused by a bad test from one caused by an old
    test."""
    knows = _learned(tmp_path)
    knows.tested("mini", "tag:a", 1000)
    row = knows.report()["rows"][0]
    assert row["measured"] == knows.measured("mini", "tag:a")
    assert row["score"] == knows.knows("mini", "tag:a")


def test_not_knowing_and_not_having_checked_are_different(tmp_path):
    """Intention: a curriculum that confuses them re-teaches what a model still
    knows. A faded score is a question, not an answer."""
    knows = _learned(tmp_path)
    assert knows.stale("mini", "tag:a") is False      # never tested is not stale
    for _ in range(8):
        knows.tested("mini", "tag:a", 1000)
    assert knows.stale("mini", "tag:a") is False


def test_the_report_says_how_many_tags_have_ever_been_tested(tmp_path):
    """Intention: THE LINE THAT WOULD HAVE CAUGHT WARP. Its measure ran 293
    times against exactly one tag and read as a working per-tag measure."""
    knows = _learned(tmp_path)
    assert knows.report()["says"] == "nothing has been tested yet"
    for _ in range(5):
        knows.tested("mini", "tag:a", 900)
    assert knows.report()["tags"] == 1              # one tag, five tests
    knows.tested("mini", "tag:b", 900)
    knows.tested("other", "tag:b", 900)
    found = knows.report()
    assert found["tags"] == 2 and found["models"] == 2
    assert knows.report("mini")["models"] == 1      # narrowed to one model


def test_a_score_records_how_many_trials_it_rests_on(tmp_path):
    """Intention: WARP's "continuous 0..1000" measure took five distinct values
    in five weeks — the mean of a three-item rubric — and nothing said so. A
    scale should be as fine as its evidence, not finer."""
    knows = _learned(tmp_path)
    knows.tested("mini", "tag:a", 916, trials=3)
    knows.tested("mini", "tag:a", 950, trials=3)
    row = knows.report()["rows"][0]
    assert row["tests"] == 2 and row["trials"] == 6
