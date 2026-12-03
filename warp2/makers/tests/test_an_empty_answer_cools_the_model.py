# WARP3/warp2/makers/tests/test_an_empty_answer_cools_the_model.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/makers/tests/test_an_empty_answer_cools_the_model.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : warp2/makers/asker.py (model_asker).
#  Description:
#    A maker's ask is put on the fleet's record (BUILD_LOG 2146). Seen
#    2026-11-20: since the tag door, granite and qwen-coder gave 1-13 chars
#    that were not tags, so every code task got empty code (0% every turn),
#    and the fleet kept choosing them because the makers never told it.
#  User intention (Andrew, 2026-10-16): get everything in working order.
# ============================================================================
"""An empty answer counts against the model that gave it; a real one counts as answered."""
from __future__ import annotations

from warp2.makers.asker import model_asker


class _Fleet:
    """A fleet with two models: one gives nothing, one answers; it remembers what was recorded."""

    def __init__(self, pick: str) -> None:
        """Intention: the model it will choose, and the record of asks."""
        self.pick = pick
        self.records = []

    def names(self, kind: str) -> list:
        """Intention: both models take every kind."""
        return ["silent", "speaker"]

    def choose(self, kind: str) -> str:
        """Intention: the chosen model."""
        return self.pick

    def ask(self, name: str, prompt: str) -> str:
        """Intention: the silent one gives nothing, the speaker gives code."""
        return "" if name == "silent" else "```python\nx = 1\n```"

    def record(self, name, kind, answered, accepted, seconds=0.0) -> dict:
        """Intention: what the asker told the fleet."""
        self.records.append({"name": name, "kind": kind, "answered": answered, "accepted": accepted})
        return {}


class _Loop:
    """Intention: a loop holding the fleet."""

    def __init__(self, fleet) -> None:
        self.fleet = fleet


def test_an_empty_answer_is_recorded_as_not_answered():
    fleet = _Fleet("silent")
    assert model_asker(_Loop(fleet), "build")("write code") == ""
    assert fleet.records == [{"name": "silent", "kind": "build", "answered": False, "accepted": None}]


def test_a_real_answer_is_recorded_as_answered():
    fleet = _Fleet("speaker")
    assert "x = 1" in model_asker(_Loop(fleet), "build")("write code")
    assert fleet.records == [{"name": "speaker", "kind": "build", "answered": True, "accepted": None}]


def test_a_record_that_fails_never_stops_the_answer():
    fleet = _Fleet("speaker")

    def broken(*args, **kwargs):
        raise RuntimeError("record down")
    fleet.record = broken
    assert "x = 1" in model_asker(_Loop(fleet), "build")("write code")
