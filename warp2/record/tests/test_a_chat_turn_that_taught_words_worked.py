# WARP2/warp2/record/tests/test_a_chat_turn_that_taught_words_worked.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_a_chat_turn_that_taught_words_worked.py
#  Used by   : pytest (and the plain runner — no pytest import).
#  Uses      : warp2/record/pathway.py (`_judged`).
#  Description:
#    A train_chat scenario can teach the say pair words without teaching any
#    tag. Measured 2026-11-02 22:11 UTC (journal seq 13868): 5 words taught,
#    speaker.pt lessons 18 -> 19, yet the receipt said worked False,
#    "nothing taught". These tests hold the judgement to what the turn did.
#  User intention (Andrew, 2026-10-16): get everything in working order; the
#    record must say what really happened.
# ============================================================================
from __future__ import annotations

from warp2.record.pathway import _judged


def _chat(acted: list) -> dict:
    """Intention: a finished train_chat result, as the chat child returns it."""
    return {"outcome": "ok", "seconds": 1.0, "value": {"acted": acted, "in_child": True}}


def test_words_taught_without_tags_is_work_done():
    """Intention: 5 words taught to the say pair, no tags — the turn worked."""
    out = _judged(_chat([{"answers": 11, "taught": [], "words_taught": 5, "turns": 2}]), None, "train_chat")
    assert "worked" not in out, out


def test_no_words_and_no_tags_is_still_nothing_taught():
    """Intention: a turn that taught neither words nor tags is still filed as nothing taught."""
    out = _judged(_chat([{"answers": 11, "taught": [], "words_taught": 0, "turns": 2}]), None, "train_chat")
    assert out.get("worked") is False and out.get("worked_why") == "nothing taught", out


def test_a_held_turn_is_not_nothing_taught():
    """Intention: a held-back scenario only scores; it is not a failure to teach (unchanged)."""
    out = _judged(_chat([{"answers": 11, "held": True, "taught": []}]), None, "train_chat")
    assert "worked" not in out, out


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("PASSED", name)
