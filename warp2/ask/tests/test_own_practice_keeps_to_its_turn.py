# WARP3/warp2/ask/tests/test_own_practice_keeps_to_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ask/tests/test_own_practice_keeps_to_its_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/ask/until.py (Until), projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    The machine's own picture practice keeps to its turn: inside a turn it
#    runs a round part by part, stops between parts when the turn is over,
#    keeps where it stopped, and the next turn picks it up there. A person's
#    ask and a call with no turn open are run as before.
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should use
#    a set amount of compute and be built to do so." (2026-10-02): "We need to
#    split it out into more small directed parts." Measured 2026-11-30: one
#    practice_centering turn given 16.9 s ran 3,614 s (BUILD_LOG 2451).
# ============================================================================
from __future__ import annotations

import time

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.ask.until import Until

PARTS = ("concepts", "weigh", "teach", "draw", "record")


class PartLearning:
    """Intention: a picture maker whose round has five parts, each taking `each` seconds; `generate` (the whole
    round in one call, the old way) is counted so a test can see which way was taken."""

    def __init__(self, each: float = 0.0) -> None:
        self.each = float(each)
        self.parts_run = []
        self.whole_rounds = 0

    def step(self, subject, state=None, wanted=None, round_no=0, **rest):
        state = dict(state or {"subject": subject, "round": round_no, "part": PARTS[0]})
        part = state["part"]
        time.sleep(self.each)
        self.parts_run.append(part)
        at = PARTS.index(part)
        if at + 1 < len(PARTS):
            state["part"] = PARTS[at + 1]
            return state, {"part": part, "seconds": self.each}, None
        result = {"approved": False, "status": "awaiting_reference_confirmation", "image_path": "miss.png",
                  "evidence": {"score": 0.4}, "missing": ["wheel"], "readers": []}
        return state, {"part": part, "seconds": self.each}, result

    def generate(self, subject, wanted=None, round_no=0, **rest):
        self.whole_rounds += 1
        self.parts_run.extend(PARTS)
        return {"approved": False, "status": "awaiting_reference_confirmation", "image_path": "miss.png",
                "evidence": {"score": 0.4}, "missing": ["wheel"], "readers": []}


def test_a_turn_that_is_over_stops_the_round_between_parts():
    """Fails on the old code: the whole round ran in one call (generate) whatever the turn."""
    learning = PartLearning(each=0.05)
    with turn(0.01):
        went = Until(learning, until_it_passes=True).make("tiger", at_a_time=1)
    assert learning.whole_rounds == 0
    assert learning.parts_run == ["concepts"]
    assert went["how"] == "more_to_do" and went["held_by"] == "turn"
    assert went["resume"]["part_state"]["part"] == "weigh"


def test_the_next_turn_picks_up_where_the_last_one_stopped():
    learning = PartLearning(each=0.0)
    with turn(0.000001):
        first = Until(learning, until_it_passes=True).make("tiger", at_a_time=1)
    with turn(60.0):
        second = Until(learning, until_it_passes=True).make("tiger", resume=first["resume"], at_a_time=1)
    assert learning.parts_run == list(PARTS)
    assert learning.whole_rounds == 0
    assert second["how"] == "more_to_do" and second["rounds"] == 1
    assert not (second["resume"] or {}).get("part_state")
    assert second["resume"]["round"] == 1 and second["resume"]["wanted"] == ["wheel"]


def test_a_long_turn_runs_one_whole_round_and_hands_back():
    learning = PartLearning(each=0.0)
    with turn(60.0):
        went = Until(learning, until_it_passes=True).make("tiger", at_a_time=1)
    assert learning.parts_run == list(PARTS)
    assert went["parts_this_turn"] == len(PARTS)


def test_with_no_turn_open_the_round_is_run_whole_as_before():
    learning = PartLearning(each=0.0)
    Until(learning, until_it_passes=True).make("tiger", at_a_time=1)
    assert learning.whole_rounds == 1


def test_a_person_asking_is_not_cut_by_the_turn():
    learning = PartLearning(each=0.0)
    with turn(0.000001):
        Until(learning, is_user_ask=True, rounds=1).make("tiger")
    assert learning.whole_rounds == 1
