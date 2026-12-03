# WARP3/projects/behemoth_eye/eye/tests/test_a_resting_part_comes_back_within_a_share.py
#
# Intention (Andrew, 2026-11-08 14:55; BUILD_LOG): a part not worth more time
# rests, its rest doubling each time - but it never waits more turns than there
# are parts, so every part is measured again at least as often as an even share
# would give it. Measured live: rests had doubled to 2^56 turns. Fails on the old
# code (due() takes no count; a long rest is never due).

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.pace import Pace  # noqa: E402


def _resting(rest, waited):
    return Pace(rounds=4, mean=-1.0, square=0.0, each=1.0, rest=rest, waited=waited)


def test_a_long_rest_ends_when_the_part_has_waited_as_many_turns_as_there_are_parts():
    pace = _resting(2 ** 56, 0)
    assert not pace.worth()
    turns = 0
    while not pace.due(among=46):
        pace.wait()
        turns += 1
    assert turns == 46


def test_a_short_rest_still_ends_at_its_own_length():
    pace = _resting(3, 0)
    for _ in range(3):
        assert not pace.due(among=46)
        pace.wait()
    assert pace.due(among=46)


def test_without_a_count_due_is_as_before():
    assert not _resting(2 ** 56, 100).due()
    assert _resting(4, 4).due()


def test_the_count_can_come_with_the_pace():
    pace = Pace.of({"pace": {"rounds": 4, "mean": -1.0, "rest": 2 ** 56, "waited": 46}}, among=46)
    assert pace.due() and not Pace.of({"pace": {"rounds": 4, "mean": -1.0, "rest": 2 ** 56, "waited": 45}}, 46).due()
