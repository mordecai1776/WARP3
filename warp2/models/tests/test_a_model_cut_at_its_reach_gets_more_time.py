# WARP3/warp2/models/tests/test_a_model_cut_at_its_reach_gets_more_time.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_a_model_cut_at_its_reach_gets_more_time.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/models/patience.py (Patience, MAX_CALL_SECONDS).
#  Description:
#    BUILD_LOG 2247. A model ended at its reach (600 s to start) gets twice the
#    reach next time, and the reach that worked is kept; a model ended before
#    its reach (its whole was smaller) only has its whole doubled. Fails on the
#    old patience.py: there the reach was a fixed 600 s, so granite-4.1-3b
#    (whole 2e13 s after 30 misses) was cut at 600 s on every cold ask.
#  User intention (Andrew, 2026-09-24): "if everything fails then it tries
#    again with more and more time until something does not fail."
# ============================================================================


def test_a_model_cut_at_its_reach_may_wait_twice_as_long_next_time(tmp_path):
    """Intention: the granite case - a whole far past the reach; each cut doubles the reach."""
    from warp2.models.patience import MAX_CALL_SECONDS, Patience
    book = Patience(tmp_path / "patience.json")
    book._row("granite")["whole"] = 23192823398400.0
    book._write()
    assert book.call_budget("granite") == MAX_CALL_SECONDS
    book.ran_out("granite")
    assert book.call_budget("granite") == MAX_CALL_SECONDS * 2
    book.ran_out("granite")
    assert book.call_budget("granite") == MAX_CALL_SECONDS * 4


def test_the_reach_that_worked_is_kept_and_survives_a_restart(tmp_path):
    """Intention: an answer keeps the reach; a new process reads the same reach from the book."""
    from warp2.models.patience import MAX_CALL_SECONDS, Patience
    book = Patience(tmp_path / "patience.json")
    book._row("granite")["whole"] = MAX_CALL_SECONDS * 100
    book._write()
    book.ran_out("granite")
    book.answered("granite")
    assert book.call_budget("granite") == MAX_CALL_SECONDS * 2
    assert Patience(tmp_path / "patience.json").call_budget("granite") == MAX_CALL_SECONDS * 2


def test_a_model_ended_before_its_reach_only_grows_its_whole(tmp_path):
    """Intention: a whole smaller than the reach is what ended the call - only that doubles."""
    from warp2.models.patience import MAX_CALL_SECONDS, Patience
    book = Patience(tmp_path / "patience.json")
    book._row("small")["whole"] = MAX_CALL_SECONDS / 4
    book._write()
    book.ran_out("small")
    assert book.whole("small") == MAX_CALL_SECONDS / 2
    assert book.reach("small") == MAX_CALL_SECONDS
    assert book.call_budget("small") == MAX_CALL_SECONDS / 2
