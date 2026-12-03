# WARP3/warp2/wise_men/tests/test_a_silent_answer_says_why.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/wise_men/tests/test_a_silent_answer_says_why.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/wise_men/rounds.py, warp2/chat_learning/asking.py,
#              warp2/wise_men/tests/test_wise_men.py (_round, FakeFleet).
#  Description:
#    When no model answers the chosen question, the round says why each one
#    gave nothing (the error it raised, or "said nothing"), stays at the
#    answer stage, and a later turn that is answered moves on as before.
#  User intention (Andrew, 2026-10-16): the builder may change the code on
#    its own to get everything in working order. 3 wise men sat at "answer"
#    from 2026-11-18 with the cause of every failure thrown away.
# ============================================================================
from __future__ import annotations

from warp2.chat_learning.asking import ask_why
from warp2.wise_men.tests.test_wise_men import FakeFleet, _round


class FailingFleet(FakeFleet):
    """Intention: a fleet whose models answer every stage but "answer", where one raises and the others say nothing."""

    def __init__(self) -> None:
        super().__init__()
        self.failing = True

    def ask(self, name: str, prompt: str) -> str:
        if self.failing and prompt.startswith("Answer this question"):
            if name == "old-a":
                raise TimeoutError("the house took longer than 120 s")
            return "  "
        return super().ask(name, prompt)


def test_ask_why_keeps_the_reason():
    """Intention: the text when there is one; otherwise the error, or "said nothing"."""
    fleet = FailingFleet()
    assert ask_why(fleet, "old-a", "Answer this question: x") == ("", "TimeoutError: the house took longer than 120 s")
    assert ask_why(fleet, "old-b", "Answer this question: x") == ("", "said nothing")
    fleet.failing = False
    assert ask_why(fleet, "old-a", "Answer this question: x")[0] == "7 times 8 is 56."


def test_no_answer_says_why_and_stays(tmp_path):
    """Intention: every model silent -> the reason for each is told and the round stays at "answer"; then it moves on."""
    fleet = FailingFleet()
    state, store, ingestor, make = _round(tmp_path, fleet)
    for _ in range(3):
        make().turn()
    got = make().turn()
    assert got["stage"] == "answer"
    assert "TimeoutError: the house took longer than 120 s" in got["did"]
    assert got["why"] == {"learner": "said nothing", "old-a": "TimeoutError: the house took longer than 120 s",
                          "old-b": "said nothing"}
    assert make().at["stage"] == "answer"
    fleet.failing = False
    assert make().turn() == {"stage": "answer", "answers": 3}
    assert make().at["stage"] == "weigh"
