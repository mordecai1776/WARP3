# WARP3/warp2/control/tests/test_a_long_pass_reads_slow.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_long_pass_reads_slow.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : warp2/control/pass_clock.py (pass_in_flight, PassBook, PassLine),
#              warp2/control/status.py and warp2/control/supervisor.py (they say it); stdlib.
#  Description:
#    BUILD_LOG 2781. On 2026-12-07 a pass ran 12.7 hours while every step in it ran under its own usual time, and
#    status said "healthy". Now the pass in flight is timed against its own phase's recent passes: far past its
#    line it reads "slow", inside it it does not, each phase by its own record, and a pass chosen before the
#    newest sitting opened is no pass in flight. The old code had no pass reading at all.
#  User intention (Andrew, 2026-10-31: "I want you to fix everything that is wrong").
# ============================================================================
from __future__ import annotations

import json
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path


def _write(state: Path, rows: list, opened: float | None = None) -> None:
    """Intention: a phase_choices record (phase, when) and a journal whose last sitting opened at `opened`."""
    (state / "work").mkdir(parents=True, exist_ok=True)
    (state / "journals").mkdir(parents=True, exist_ok=True)
    (state / "work" / "phase_choices.jsonl").write_text(
        "".join(json.dumps({"when": when, "chosen": phase}) + "\n" for phase, when in rows), encoding="utf-8")
    lines = []
    if opened is not None:
        lines.append(json.dumps({"verb": "open_session", "ts": datetime.fromtimestamp(opened, timezone.utc).isoformat()}))
    lines.append(json.dumps({"verb": "do_work", "ts": "x"}))
    (state / "journals" / "continuous.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _history(start: float) -> tuple:
    """Intention: ten research passes of about 1,000 s and ten training passes of about 10,000 s, alternating."""
    rows, t = [], start
    for i in range(10):
        rows.append(("research", t)); t += 1000 + 20 * (i % 3)
        rows.append(("training", t)); t += 10000 + 300 * (i % 3)
    return rows, t


class ALongPassReadsSlow(unittest.TestCase):
    """Intention: the pass clock reads a long pass as slow against its own history."""

    def test_a_pass_far_past_its_own_phases_line_reads_slow(self):
        """Intention: a pass far past its own phases line reads slow."""
        from warp2.control.pass_clock import pass_in_flight
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            rows, t = _history(1_000_000.0)
            rows.append(("research", t))
            _write(state, rows, opened=1_000_000.0 - 10)
            said = pass_in_flight(state, now=t + 9000)
            self.assertEqual(said["phase"], "research")
            self.assertEqual(said["basis"], "measured")
            self.assertTrue(said["slow"])
            self.assertGreater(said["times_usual"], 8)

    def test_each_phase_is_timed_by_its_own_passes(self):
        """Intention: each phase is timed by its own passes."""
        from warp2.control.pass_clock import pass_in_flight
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            rows, t = _history(1_000_000.0)
            rows.append(("training", t))
            _write(state, rows, opened=1_000_000.0 - 10)
            said = pass_in_flight(state, now=t + 9000)
            self.assertFalse(said["slow"], said)
            self.assertLess(said["times_usual"], 1.0)

    def test_a_pass_chosen_before_the_newest_sitting_is_not_in_flight(self):
        """Intention: a pass chosen before the newest sitting is not in flight."""
        from warp2.control.pass_clock import pass_in_flight
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            rows, t = _history(1_000_000.0)
            rows.append(("research", t))
            _write(state, rows, opened=t + 60)
            self.assertEqual(pass_in_flight(state, now=t + 9000), {})

    def test_too_few_passes_say_unmeasured_not_slow(self):
        """Intention: too few passes say unmeasured not slow."""
        from warp2.control.pass_clock import pass_in_flight
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            _write(state, [("wiring", 100.0), ("work", 700.0), ("wiring", 5000.0)])
            said = pass_in_flight(state, now=99999.0)
            self.assertEqual(said["basis"], "unmeasured")
            self.assertNotIn("slow", said)

    def test_status_and_supervisor_say_the_pass(self):
        """Intention: status and the supervisor both say the pass in flight and whether it is slow."""
        root = Path(__file__).resolve().parents[1]
        self.assertIn("pass_in_flight", (root / "status.py").read_text(encoding="utf-8"))
        self.assertIn('row["pass_slow"]', (root / "supervisor.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
