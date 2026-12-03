# WARP3/warp2/models/tests/test_a_chat_ask_keeps_to_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_a_chat_ask_keeps_to_its_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/models/turn_wait.py, warp2/models/roster.py (_house: the answer),
#              warp2/models/patience.py, warp2/chat_learning/simulate.py,
#              projects/behemoth_eye/eye/turn_clock.py.
#  Description:
#    Inside the chat's conversation a house ask waits no longer than what is left of the turn, an ask after the
#    turn's end is not sent, and a miss at the turn's end does not double the model's wait (BUILD_LOG 2423).
#    Outside it, the wait is the model's learned patience, as before. On 2026-11-29 a 600 s train_chat turn ran
#    past 40 minutes on asks of 581 s and 578 s.
#  User intention (Andrew, 2026-09-24): "if there really has to be one make it adaptive".
# ============================================================================
"""A chat ask keeps to its turn; other asks keep their learned wait."""
from __future__ import annotations

import pytest

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.models.patience import Patience
from warp2.models.turn_wait import asks_keep_to_the_turn


def _answer(tmp_path, monkeypatch, said):
    from warp2.house import client as house_client
    from warp2.models import roster

    def chat(self, model, prompt, tokens=0):
        said.append(self.wait)
        if said and said[0] == "cut":
            raise TimeoutError("cut")
        return "an answer"
    monkeypatch.setattr(house_client.HouseClient, "chat", chat)
    book = Patience(tmp_path / "patience.json")
    return roster._house(tmp_path, tmp_path, "m", {}, book), book


def test_inside_the_conversation_the_wait_is_what_is_left_of_the_turn(tmp_path, monkeypatch):
    waits = []
    answer, book = _answer(tmp_path, monkeypatch, waits)
    budget = book.call_budget("m")
    with turn(30.0), asks_keep_to_the_turn():
        assert answer("hello") == "an answer"
    assert 0 < waits[0] <= 30.0 < budget


def test_outside_the_conversation_the_turn_does_not_shorten_the_wait(tmp_path, monkeypatch):
    waits = []
    answer, book = _answer(tmp_path, monkeypatch, waits)
    with turn(30.0):
        answer("hello")
    assert waits[0] == book.call_budget("m")


def test_an_ask_after_the_turn_is_spent_is_not_sent(tmp_path, monkeypatch):
    from warp2.models.backends import Unreachable
    waits = []
    answer, book = _answer(tmp_path, monkeypatch, waits)
    with turn(0.0001), asks_keep_to_the_turn():
        import time
        time.sleep(0.01)
        with pytest.raises(Unreachable):
            answer("hello")
    assert waits == []
    assert book._now("m")["missed"] == 0


def test_a_miss_at_the_turns_end_does_not_double_the_models_wait(tmp_path, monkeypatch):
    from warp2.models.backends import Unreachable
    waits = ["cut"]
    answer, book = _answer(tmp_path, monkeypatch, waits)
    with turn(30.0), asks_keep_to_the_turn():
        with pytest.raises(Unreachable):
            answer("hello")
    assert book._now("m")["missed"] == 0
    with pytest.raises(Unreachable):
        answer("hello")                                  # outside the turn a miss is the model's, as before
    assert book._now("m")["missed"] == 1


def test_the_conversation_keeps_its_asks_to_the_turn(monkeypatch):
    from warp2.chat_learning import simulate
    from warp2.models import turn_wait
    seen = []
    monkeypatch.setattr(simulate, "_converse", lambda *a, **k: seen.append(bool(turn_wait._KEEPING)) or {})
    simulate.converse(None, None, [], None)
    assert seen == [True] and not turn_wait._KEEPING
