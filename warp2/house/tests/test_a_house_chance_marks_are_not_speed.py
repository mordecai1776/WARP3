# WARP3/warp2/house/tests/test_a_house_chance_marks_are_not_speed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_chance_marks_are_not_speed.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{server,text_runner}.py.
#  Description:
#    A yes/no chance's made tokens are mark tokens its scoring loop added,
#    not words of an answer: its counts say so (`made_are`), and its line
#    gives no seconds per token. An answer's line still does. (Fails on the
#    old code: granite row 7d887c74, 2026-11-28 03:07Z, made 1 mark in
#    130.1 s of scoring and read as 130.1 s per token - Codex 659.)
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    BUILD_LOG 2355.
# ============================================================================
from __future__ import annotations

from warp2.house import server
from warp2.house.text_runner import CHANCE_STEPS, answer_counts, chance_counts


def test_chance_counts_say_their_made_tokens_are_marks():
    """Intention: the label rides with the counts; the counts are an answer's otherwise."""
    said = chance_counts(20, 1, CHANCE_STEPS + 1)
    assert said["made_are"] == "added marks"
    assert {k: said[k] for k in ("prompt_tokens", "made_tokens", "asked_tokens")} == answer_counts(20, 1, CHANCE_STEPS + 1)


def test_a_chance_line_gives_no_seconds_per_token():
    """Intention: 130.1 s of scoring for one added mark is not a decode speed."""
    last = {"loaded": False, "load_seconds": 0.0, "answer": chance_counts(20, 1, CHANCE_STEPS + 1)}
    took = server.took_from(130.1, last)
    assert took["answer"]["made_are"] == "added marks"
    assert "seconds_per_token" not in took["answer"]


def test_an_answer_line_still_gives_seconds_per_token():
    """Intention: an answer's words keep their speed per token (BUILD_LOG 2327)."""
    took = server.took_from(20.0, {"loaded": False, "load_seconds": 0.0, "answer": answer_counts(10, 4, 8)})
    assert took["answer"]["seconds_per_token"] == 5.0
