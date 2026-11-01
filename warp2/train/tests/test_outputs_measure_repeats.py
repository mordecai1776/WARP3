# WARP2/warp2/train/tests/test_outputs_measure_repeats.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_outputs_measure_repeats.py
#  Used by   : pytest (and WARP2/CHECK_FIXES.bat).
#  Uses      : warp2/train/outputs.py (Outputs, repeated_share).
#  Description:
#    Every answer kept in outputs.jsonl carries "repeats": the share of its
#    lines and sentences that say again what was said before. A looping
#    answer reads high, a clean one zero, a one-piece answer has no reading.
#  User intention (relay muse-24, Andrew's "slopes, not verdicts"): the
#    trained adapters loop; keep the loop rate on every answer as a
#    temperature, so it can be followed adapter to adapter.
# ============================================================================
from __future__ import annotations

import json

from warp2.train.outputs import Outputs, repeated_share


def test_a_loop_reads_high_and_a_clean_answer_zero():
    """Intention: the measure itself — a line said ten times, a sentence said ten times, and plain lines."""
    assert repeated_share("# Header\n" * 10) == 0.9
    assert repeated_share("It is so. " * 10) == 0.9
    assert repeated_share("one\ntwo\nthree") == 0.0
    assert repeated_share("just one line") is None


def test_every_kept_answer_carries_its_repeats(tmp_path):
    """Intention: the kept line in outputs.jsonl holds the measure, and leaves it out when it cannot be read."""
    outputs = Outputs(tmp_path)
    outputs.keep("m", "p", "same line\n" * 4)
    outputs.keep("m", "p", "short")
    rows = [json.loads(line) for line in (tmp_path / "training" / "outputs.jsonl").read_text().splitlines()]
    assert rows[0]["repeats"] == 0.75
    assert "repeats" not in rows[1]
