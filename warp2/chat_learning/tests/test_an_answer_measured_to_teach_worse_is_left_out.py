# WARP3/warp2/chat_learning/tests/test_an_answer_measured_to_teach_worse_is_left_out.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/chat_learning/tests/
#              test_an_answer_measured_to_teach_worse_is_left_out.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/chat_learning/lessons.py (_worth_teaching_from),
#              warp2/chat_learning/ledger.py (Ledger, TEACHING).
#  Description:
#    NEVER TEACH FROM WHAT MEASURED WORSE. A teaching score is how much the
#    rest of the set's loss fell when the Eye was taught one tag from that
#    answer, so a negative score is an answer measured to make the Eye worse
#    at that thing. Such an answer is left out of the next teaching of that
#    thing - but only once there is a measure to leave it out on, and never
#    when leaving it out would take away one whole side of the lesson, since
#    then the tag teaches nothing at all.
#  User intention (Andrew, 2026-11-30 16:25): "get it all done" - of the ways
#    to improve things, never keep a change that measured worse, which is the
#    rule the compression mine already works by. Measured on the live ledger
#    that day: 16 of 18 teaching scores negative, every source still taught
#    from. BUILD_LOG 2462.
# ============================================================================
"""An answer whose maker has been measured to teach this thing worse is left out."""
from warp2.chat_learning.ledger import TEACHING, Ledger
from warp2.chat_learning.lessons import _worth_teaching_from


def _answers():
    """Intention: three answers for one thing - two that say it is the thing, one that says it is not."""
    return [("piece good", {"a thing": 0.9}, "model:good"),
            ("piece bad", {"a thing": 0.8}, "model:bad"),
            ("piece not", {}, "model:other")]


def test_everything_is_taught_from_while_nothing_has_been_measured(tmp_path):
    ledger = Ledger(tmp_path)
    assert _worth_teaching_from(ledger, "a thing", _answers()) == _answers()


def test_a_maker_measured_to_make_it_worse_is_left_out(tmp_path):
    ledger = Ledger(tmp_path)
    ledger.add(TEACHING, "model:bad", "a thing", -1.127)
    ledger.add(TEACHING, "model:good", "a thing", 0.124)
    left = _worth_teaching_from(ledger, "a thing", _answers())
    assert [row[2] for row in left] == ["model:good", "model:other"]
    # the measure is for THAT thing only: another thing it has never taught badly is taught from as before
    assert len(_worth_teaching_from(ledger, "another thing", _answers())) == 3


def test_leaving_it_out_is_not_done_when_it_would_take_a_whole_side_away(tmp_path):
    # Intention: with the only answer that says "it is the thing" left out, the lesson has nothing to learn from;
    # a measure is worth more than a guess, so the lesson goes on as it was.
    ledger = Ledger(tmp_path)
    ledger.add(TEACHING, "model:good", "a thing", -0.4)
    ledger.add(TEACHING, "model:bad", "a thing", -0.4)
    assert len(_worth_teaching_from(ledger, "a thing", _answers())) == 3


def test_a_measure_that_is_not_worse_is_not_left_out(tmp_path):
    ledger = Ledger(tmp_path)
    ledger.add(TEACHING, "model:bad", "a thing", 0.0)
    ledger.add(TEACHING, "model:good", "a thing", 0.003)
    assert len(_worth_teaching_from(ledger, "a thing", _answers())) == 3
