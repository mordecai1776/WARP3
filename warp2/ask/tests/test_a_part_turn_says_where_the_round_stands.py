# WARP3/warp2/ask/tests/test_a_part_turn_says_where_the_round_stands.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ask/tests/test_a_part_turn_says_where_the_round_stands.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/ask/until.py.
#  Description:
#    A picture turn that ends between parts judged nothing. It must say where
#    the round stands, not "the readers scored it None" (BUILD_LOG 2497).
#  User intention (Andrew, 2026-10-02):
#    "split it out into more small directed parts."
# ============================================================================
from __future__ import annotations

from warp2.ask.until import Until


class Parted:
    """Intention: a stand-in round of three parts; only the last one is read by a reader."""

    def step(self, subject, state=None, wanted=None, round_no=0):
        """Intention: move one part on; give a reader's result only when the third part ends."""
        state = dict(state or {"round": round_no, "part": "concepts"})
        order = ["concepts", "weigh", "teach", "draw"]
        state["part"] = order[order.index(state["part"]) + 1]
        report = {"subject": subject, "round": state["round"], "part": state["part"], "seconds": 0.1}
        if state["part"] != "draw":
            return state, report, None
        return state, report, {"approved": False, "status": "awaiting_reference_confirmation",
                               "image_path": "a.png", "evidence": {"score": 0.2},
                               "missing": [], "readers": [{"difference": "no sphere"}]}


def test_a_turn_between_parts_says_where_the_round_stands():
    """Intention: no reader looked, so no score is reported; the part it goes on at is."""
    got = Until(Parted(), rounds=6, until_it_passes=True, one_part=True).make("sphere")
    assert got["how"] == "more_to_do"
    assert "None" not in got["said"]
    assert got["said"] == "round 1 not judged yet; it goes on at part weigh"


def test_a_judged_round_still_says_what_the_reader_said():
    """Intention: the change touches only turns with nothing judged."""
    until = Until(Parted(), rounds=6, until_it_passes=True, one_part=True)
    got = until.make("sphere")
    got = until.make("sphere", resume=got["resume"])
    got = until.make("sphere", resume=got["resume"])
    assert got["said"] == "no sphere"


def test_no_part_state_says_nothing_was_judged():
    """Intention: an answer with neither a result nor a part still says something true."""
    assert Until._going_on(None) == "no round was judged this turn"
