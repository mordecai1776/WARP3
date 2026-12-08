# WARP3/warp2/control/tests/test_a_slow_pass_names_its_steps.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_slow_pass_names_its_steps.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : warp2/control/pass_clock.py (pass_in_flight, PassSteps); stdlib.
#  Description:
#    BUILD_LOG 2782. A pass that reads slow names what took its time, read from the journal (Muse 3321): its three
#    longest steps with their seconds, longest first, the step running now among them, and the longest gap between
#    steps when waiting is what made it slow. A pass inside its line carries none of this. The old code said only
#    "slow" and its size.
#  User intention (Andrew, 2026-10-31: "I want you to fix everything that is wrong").
# ============================================================================
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path


def _iso(when: float) -> str:
    """Intention: a journal timestamp."""
    return datetime.fromtimestamp(when, timezone.utc).isoformat()


def _state(tmp: str, steps: list, running=None) -> tuple:
    """Intention: twenty past research passes of ~1,000 s, a research pass begun at `since`, the given finished steps
    (verb, seconds from since it ended, seconds it took) and an optional running step (verb, began after since)."""
    state = Path(tmp)
    (state / "work").mkdir(parents=True)
    (state / "journals").mkdir(parents=True)
    (state / "lanes").mkdir(parents=True)
    t, rows = 1_000_000.0, []
    for i in range(20):
        rows.append({"when": t, "chosen": "research"}); t += 1000 + 20 * (i % 3)
    since = t
    rows.append({"when": since, "chosen": "research"})
    (state / "work" / "phase_choices.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    lines = [json.dumps({"verb": "open_session", "ts": _iso(1_000_000.0 - 10)})]
    lines += [json.dumps({"verb": verb, "ts": _iso(since + end), "seconds": took}) for verb, end, took in steps]
    (state / "journals" / "continuous.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if running:
        (state / "lanes" / "continuous.now.json").write_text(
            json.dumps({"doing": running[0], "since": since + running[1]}), encoding="utf-8")
    return state, since


class ASlowPassNamesItsSteps(unittest.TestCase):
    """Intention: a slow pass names the steps that made it slow."""

    def test_a_slow_pass_names_its_three_longest_steps_longest_first(self):
        """Intention: a slow pass names its three longest steps longest first."""
        from warp2.control.pass_clock import pass_in_flight
        with tempfile.TemporaryDirectory() as tmp:
            steps = [("a", 100, 100), ("b", 4100, 4000), ("c", 4300, 200), ("d", 7300, 3000)]
            state, since = _state(tmp, steps, running=("e", 7300))
            said = pass_in_flight(state, now=since + 9000)
            self.assertTrue(said["slow"])
            self.assertEqual([s["verb"] for s in said["longest_steps"]], ["b", "d", "e"])
            self.assertEqual(said["longest_steps"][0]["seconds"], 4000.0)
            self.assertTrue(said["longest_steps"][2]["running"])
            self.assertIn("times_usual", said)

    def test_a_pass_slow_from_waiting_names_the_gap(self):
        """Intention: a pass slow from waiting names the gap."""
        from warp2.control.pass_clock import pass_in_flight
        with tempfile.TemporaryDirectory() as tmp:
            state, since = _state(tmp, [("a", 100, 100), ("b", 8900, 100)])
            said = pass_in_flight(state, now=since + 9000)
            self.assertTrue(said["slow"])
            self.assertEqual(said["longest_gap"]["seconds"], 8700.0)
            self.assertEqual(said["in_steps_seconds"], 200.0)

    def test_a_pass_inside_its_line_names_nothing(self):
        """Intention: a pass inside its line names nothing."""
        from warp2.control.pass_clock import pass_in_flight
        with tempfile.TemporaryDirectory() as tmp:
            state, since = _state(tmp, [("a", 500, 500)])
            said = pass_in_flight(state, now=since + 600)
            self.assertFalse(said["slow"])
            self.assertNotIn("longest_steps", said)


if __name__ == "__main__":
    unittest.main()
