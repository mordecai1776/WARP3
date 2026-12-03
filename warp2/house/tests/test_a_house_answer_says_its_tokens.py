# WARP3/warp2/house/tests/test_a_house_answer_says_its_tokens.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_answer_says_its_tokens.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{server,house,text_runner}.py.
#  Description:
#    A house language-model answer's line says how long the answer was: the
#    prompt's tokens, the tokens made, the most asked, and the working
#    seconds per token made. (Fails on the old code, which kept no token
#    counts: on 2026-11-27 one granite-4.1-3b answer worked 3,179 s against
#    its usual 100-150 s, holding the runner 57 minutes, and its line could
#    not say whether the answer was long or each token was slow.)
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    BUILD_LOG 2327.
# ============================================================================
from __future__ import annotations

from warp2.house import server
from warp2.house.house import House
from warp2.house.text_runner import answer_counts


class _Runner:
    """Intention: a held model that answers and keeps its counts as the text runner does."""

    where = "card"

    def __init__(self):
        self.counted = {}

    def answer(self, prompt, tokens, wait=0.0):
        self.counted = answer_counts(12, 40, tokens)
        self.cut = False
        return "ok"


class _Shelf:
    def find(self, name):
        return {"kind": "text", "path": "x", "adapter": None}


class _Keeper:
    def __init__(self, runner):
        self.runner = runner

    def get(self, name):
        return self.runner


def test_the_counts_are_what_was_given():
    assert answer_counts(12, 40, 256) == {"prompt_tokens": 12, "made_tokens": 40, "asked_tokens": 256}
    assert answer_counts(5, -1, 8)["made_tokens"] == 0


def test_a_chat_puts_the_counts_on_last(tmp_path):
    house = House(tmp_path, tmp_path, shelf=_Shelf(), keeper=_Keeper(_Runner()))
    house.chat("m", "hi", tokens=64)
    assert house.last["answer"] == {"prompt_tokens": 12, "made_tokens": 40, "asked_tokens": 64}
    house.chat("m", "hi", tokens=64, wait=100.0)
    assert house.last["answer"]["made_tokens"] == 40


def test_the_line_says_seconds_per_token():
    took = server.took_from(20.0, {"loaded": False, "load_seconds": 0.0,
                                   "answer": {"prompt_tokens": 12, "made_tokens": 40, "asked_tokens": 64}})
    assert took["answer"]["made_tokens"] == 40
    assert took["answer"]["seconds_per_token"] == 0.5


def test_a_line_with_no_counts_is_as_before():
    took = server.took_from(3.0, {"loaded": True, "load_seconds": 1.0})
    assert "answer" not in took and took["work_seconds"] == 2.0
