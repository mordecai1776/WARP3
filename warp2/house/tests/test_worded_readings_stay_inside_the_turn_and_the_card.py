# WARP3/warp2/house/tests/test_worded_readings_stay_inside_the_turn_and_the_card.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_worded_readings_stay_inside_the_turn_and_the_card.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/worded_check.py.
#  Description:
#    BUILD_LOG 2634. The held-back asks are read shortest first; a new ask is read only while the answerer says
#    the card has its room; an ask already read once is read again whatever the room, so before and after are
#    always the same asks.
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should use a set amount of compute and be
#    built to do so."
# ============================================================================
"""Worded readings: shortest ask first, and no new ask the card has no room for."""
from __future__ import annotations

from warp2.house import worded_check
from warp2.house.worded_check import WordedCheck, asks_of

GOOD = '[[say "the store reads the lane"] answer]'


def _held() -> list:
    """Intention: three door asks of different lengths, the longest first in key order."""
    return [{"key": "a", "prompt": '[[say "' + "long " * 40 + '"] prompt]', "answer": GOOD, "kind": worded_check.DOOR},
            {"key": "b", "prompt": '[[say "short"] prompt]', "answer": GOOD, "kind": worded_check.DOOR},
            {"key": "c", "prompt": '[[say "' + "mid " * 10 + '"] prompt]', "answer": GOOD, "kind": worded_check.DOOR}]


class _Say:
    """Intention: a stand-in answerer whose card has room for the asks named in `room`."""

    def __init__(self, room: set) -> None:
        self.room, self.said = set(room), []

    def fits(self, lesson: dict) -> bool:
        return lesson["key"] in self.room

    def __call__(self, lesson: dict, bare: bool = False) -> str:
        self.said.append(lesson["key"])
        return GOOD


def test_the_shortest_asks_are_read_first():
    """Intention: the order is by the prompt's length, not by key."""
    assert [ask["key"] for ask in asks_of(_held(), 3)] == ["b", "c", "a"]
    assert [ask["key"] for ask in asks_of(_held(), 1)] == ["b"]


def test_a_new_ask_is_read_only_while_the_card_has_its_room():
    """Intention: the first is always read; reading stops at the first ask that does not fit."""
    say = _Say({"c"})
    assert WordedCheck(asks_of(_held(), 3), say).read() == {"b": True, "c": True}
    assert say.said == ["b", "c"]
    none = _Say(set())
    assert WordedCheck(asks_of(_held(), 3), none).read() == {"b": True}


def test_an_ask_read_before_is_read_again_whatever_the_room():
    """Intention: after teaching the same asks are read - the room is not asked about again."""
    say = _Say(set())
    assert WordedCheck(asks_of(_held(), 3), say).read(only={"b", "c"}) == {"b": True, "c": True}
