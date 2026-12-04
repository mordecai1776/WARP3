# WARP3/warp2/models/tests/test_the_wait_comes_back_down_to_what_worked.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_the_wait_comes_back_down_to_what_worked.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/models/patience.py, warp2/models/roster.py (_house: the answer), warp2/house/client.py.
#  Description:
#    A model's wait grows while it keeps missing and comes back to what the model needs as soon as it answers
#    (BUILD_LOG 2342). Before, it only ever doubled: granite-4.1-3b's stood at 4800 s and on 2026-11-27 the runner
#    waited on one house ask from 17:04 until it was restarted at 17:42. And an answer cut while the house had no
#    room is not counted against the model.
#  User intention (Andrew, 2026-09-24): "if there really has to be one make it adaptive"; 2026-11-27 17:45: "Do it".
# ============================================================================
"""The learned wait follows what the model needs - up while it misses, back when it answers."""
from __future__ import annotations

from warp2.models.patience import GROWTH, MAX_CALL_SECONDS, Patience


def test_a_model_with_no_measured_answer_keeps_the_old_reach(tmp_path):
    book = Patience(tmp_path / "patience.json")
    assert book.reach("m") == MAX_CALL_SECONDS
    book.answered("m")                                        # an answer with no time said (the other backends)
    assert book.reach("m") == MAX_CALL_SECONDS


def test_the_reach_is_twice_what_worked_and_grows_only_while_it_misses(tmp_path):
    book = Patience(tmp_path / "patience.json")
    book._change("m", lambda row: row.update(reach=4800.0, whole=1e15, missed=35))      # as granite stood
    assert book.call_budget("m") == 4800.0
    book.answered("m", 700.0)                                  # it answers: a cold load and its answer took 700 s
    assert book.call_budget("m") == 700.0 * GROWTH             # back to what it needs, not 4800 s
    book.ran_out("m")
    book.ran_out("m")
    assert book.call_budget("m") == 700.0 * GROWTH ** 3        # two misses in a row: doubled twice
    book.answered("m", 30.0)                                   # a quick answer ends the misses; the longest that worked is kept
    assert book.call_budget("m") == 700.0 * GROWTH
    assert Patience(tmp_path / "patience.json").call_budget("m") == 700.0 * GROWTH      # kept across a restart


def test_a_quick_model_is_never_given_less_than_where_every_model_starts(tmp_path):
    book = Patience(tmp_path / "patience.json")
    book.answered("m", 2.0)
    assert book.reach("m") == MAX_CALL_SECONDS


def test_an_answer_cut_while_the_house_had_no_room_is_not_counted_against_the_model(tmp_path, monkeypatch):
    from warp2.house import client as house_client
    from warp2.models import roster
    from warp2.models.backends import Unreachable
    said = {"short": True}

    def chat(self, model, prompt, tokens=0):
        ended = TimeoutError("cut")
        ended.short_of_room = said["short"]
        raise ended
    monkeypatch.setattr(house_client.HouseClient, "chat", chat)
    book = Patience(tmp_path / "patience.json")
    answer = roster._house(tmp_path, tmp_path, "m", {}, book)
    for short, missed in ((True, 0), (False, 1)):
        said["short"] = short
        try:
            answer("hello")
        except Unreachable:
            pass
        assert book._now("m")["missed"] == missed


def test_one_slow_answer_falls_out_of_the_wait_once_the_model_answers_quicker_again(tmp_path):
    """Intention (BUILD_LOG 2608): the reach is by the longest of the recent answers, not of every answer ever.
    Fails on the old code: one 3,009 s answer (granite-4.1-3b while the house had no room) kept its reach at
    6,018 s for good, and the doctor's sweep waited on one ask for over an hour on 2026-12-04."""
    from warp2.models.patience import RECENT_ANSWERS
    book = Patience(tmp_path / "patience.json")
    book._change("m", lambda row: row.update(worked=3009.0, reach=6018.0, whole=1e15))   # as granite stood
    book.answered("m", 300.0)
    assert book.call_budget("m") == 3009.0 * GROWTH          # the old slow answer is still one of the recent ones
    for _ in range(RECENT_ANSWERS - 1):
        book.answered("m", 300.0)
    assert book.call_budget("m") == max(MAX_CALL_SECONDS, 300.0 * GROWTH)   # it has fallen out
    book.answered("m", 900.0)                                 # a slow answer widens the wait at once
    assert book.call_budget("m") == 900.0 * GROWTH
    assert Patience(tmp_path / "patience.json").call_budget("m") == 900.0 * GROWTH    # kept across a restart
