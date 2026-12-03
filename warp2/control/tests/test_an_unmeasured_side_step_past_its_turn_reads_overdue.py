# WARP3/warp2/control/tests/test_an_unmeasured_side_step_past_its_turn_reads_overdue.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_an_unmeasured_side_step_past_its_turn_reads_overdue.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : warp2/control/overdue.py (step_in_flight),
#              warp2/control/turn_given.py (note_turn_given); (stdlib) json,
#              os, tempfile, time, pathlib, unittest.
#  Description:
#    BUILD_LOG 2517. On 2026-12-02 write_notes_on_the_sources, on its first
#    turn ever, held the runner 4,220 s while status said "healthy": a step
#    with no measured usual was never called overdue. Now a side step with no
#    measured usual is timed by the turn the lane gave it plus the wait the
#    warp allows any unmeasured step. The old code reads it not overdue.
#  User intention (Andrew, 2026-10-31: "I want you to fix everything that is
#    wrong").
# ============================================================================
from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from warp2.control.overdue import step_in_flight
from warp2.control.turn_given import note_turn_given


class UnmeasuredSideStepPastItsTurn(unittest.TestCase):
    """An unmeasured side step far past its given turn reads overdue; one inside it does not."""

    def _state(self, began_ago: float, turn: float) -> Path:
        """Intention: a state whose journal was last written before the notes step began `began_ago` seconds back,
        with that step's turn given as `turn` seconds and no measured usual for it."""
        state = Path(tempfile.mkdtemp())
        (state / "journals").mkdir()
        (state / "work").mkdir()
        journal = state / "journals" / "continuous.jsonl"
        journal.write_text(json.dumps({"verb": "take_what_was_asked_for", "seq": 1}) + "\n", encoding="utf-8")
        began = time.time() - began_ago
        os.utime(journal, (began - 1, began - 1))
        (state / "work" / "side_turns.json").write_text(
            json.dumps({"write_notes_on_the_sources": began}), encoding="utf-8")
        (state / "deadlines.json").write_text(json.dumps({}), encoding="utf-8")
        note_turn_given(state, "write_notes_on_the_sources", turn, now=began + 0.5)
        return state

    def test_far_past_its_turn_is_overdue(self) -> None:
        """Intention: the 2026-12-02 case - 4,160 s into a 600 s turn - reads overdue (the old code said no)."""
        step = step_in_flight(self._state(4160.0, 600.0))
        self.assertEqual(step.get("verb"), "write_notes_on_the_sources")
        self.assertEqual(step.get("lane"), "side")
        self.assertTrue(step.get("overdue"))
        self.assertEqual(step.get("turn_seconds"), 600.0)

    def test_inside_its_turn_and_the_unmeasured_wait_is_not(self) -> None:
        """Intention: a first turn still inside its turn plus the unmeasured wait is not called overdue."""
        step = step_in_flight(self._state(700.0, 600.0))
        self.assertFalse(step.get("overdue"))

    def test_a_turn_given_to_another_step_is_not_used(self) -> None:
        """Intention: the word on disk is about one step; a different step in flight is not timed by it."""
        state = self._state(4160.0, 600.0)
        note_turn_given(state, "some_other_step", 600.0, now=time.time() - 4159.0)
        self.assertFalse(step_in_flight(state).get("overdue"))


if __name__ == "__main__":
    unittest.main()
