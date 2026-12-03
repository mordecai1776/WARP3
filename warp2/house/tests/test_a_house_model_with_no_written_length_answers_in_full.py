# WARP3/warp2/house/tests/test_a_house_model_with_no_written_length_answers_in_full.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_model_with_no_written_length_answers_in_full.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/house/house.py (House.chat, ANSWER_TOKENS),
#              warp2/models/roster.py (_house - a "house" model asked through
#              the house's client).
#  Description:
#    A house language model whose models.json entry has no "max_tokens"
#    (granite-4.1-3b and qwen2.5-coder-1.5b-instruct) used to be given ONE
#    new token per answer: the roster sent 0 and the house read 0 as 1. Every
#    judge answer from those two was 1 to 6 characters and no judge line could
#    be read (state/training/outputs.jsonl, 2026-11-10 to 11-17). Now:
#      - the house gives such a model ANSWER_TOKENS (1024), the same length a
#        model run in its own process gets;
#      - the roster asks the house for ANSWER_TOKENS when the entry says
#        nothing, so the fix holds even before the running house is restarted;
#      - an entry that does say "max_tokens" is still asked for exactly that.
#  User intention (Andrew, 2026-09-24): "Then a set of models will all score
#    their work and give tags." - a judge cut off after one token scores
#    nothing. (BUILD_LOG 1705.)
# ============================================================================
from __future__ import annotations

from warp2.house.house import ANSWER_TOKENS, House


class _Runner:
    """Intention: a held language model that only notes how many tokens it was allowed."""

    where = "test"

    def __init__(self) -> None:
        """Intention: nothing asked yet."""
        self.allowed = []

    def answer(self, prompt: str, tokens: int) -> str:
        """Intention: note the length allowed, answer with a fixed word."""
        self.allowed.append(tokens)
        return "ok"


class _Shelf:
    """Intention: one text model on the shelf, with the roster entry given."""

    def __init__(self, entry: dict) -> None:
        """Intention: the entry the shelf finds for any name."""
        self.entry = entry

    def find(self, name: str) -> dict:
        """Intention: the one entry."""
        return self.entry


class _Keeper:
    """Intention: the runner already held."""

    def __init__(self, runner) -> None:
        """Intention: the runner to hand back."""
        self.runner = runner

    def get(self, name: str):
        """Intention: the held runner."""
        return self.runner


def _house(tmp_path, entry):
    """Intention: a house with one held text model and the given entry."""
    runner = _Runner()
    house = House(tmp_path, tmp_path / "state", shelf=_Shelf(entry), keeper=_Keeper(runner))
    return house, runner


def test_a_house_model_with_no_written_length_is_not_cut_to_one_token(tmp_path):
    house, runner = _house(tmp_path, {"name": "granite", "kind": "text", "max_tokens": None})
    house.chat("granite", "judge this", 0)
    assert runner.allowed == [ANSWER_TOKENS]
    assert ANSWER_TOKENS > 1


def test_a_written_length_or_an_asked_length_still_wins(tmp_path):
    house, runner = _house(tmp_path, {"name": "qwen", "kind": "text", "max_tokens": 2048})
    house.chat("qwen", "judge this", 0)
    house.chat("qwen", "judge this", 64)
    assert runner.allowed == [2048, 64]


def test_the_roster_asks_the_house_for_a_full_answer_when_the_entry_says_nothing(tmp_path, monkeypatch):
    from warp2.house import client as client_module
    from warp2.models import roster

    asked = []

    def chat(self, model, prompt, tokens=0):
        """Intention: the house's answer, noting the length the roster asked for."""
        asked.append((model, tokens))
        return "ok"

    monkeypatch.setattr(client_module.HouseClient, "chat", chat)
    roster._house(tmp_path, tmp_path / "state", "coder", {"name": "coder", "how": "house"})("judge this")
    roster._house(tmp_path, tmp_path / "state", "qwen", {"name": "qwen", "how": "house", "max_tokens": 2048})("x")
    assert asked == [("coder", ANSWER_TOKENS), ("qwen", 2048)]
