# WARP3/warp2/control/tests/test_stall_trial.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_stall_trial.py
#  Uses      : warp2/control/stall_trial.py, warp2/control/watcher.py.
#  Description:
#    The synthetic stall trial logs its three residuals, each with both
#    clocks and the load, says "synthetic", and keeps its record under
#    state/diagnostics/stall_trials.jsonl. Fails on the old code (no trial).
#  User intention (Andrew, 2026-10-16: "get everything in working order").
# ============================================================================
"""The synthetic stall trial logs all three residuals."""
from __future__ import annotations

import json

from warp2.control import stall_trial
from warp2.control.watcher import LOOK_EVERY, STALE


def test_both_stale_ages_match_what_was_put_in(tmp_path):
    """Intention: each reader's age is the staleness put in, within a second."""
    got = stall_trial.both_stale(tmp_path / "a", 1800.0)
    assert abs(got["runner_minus_put_in"]) < 1.0
    assert abs(got["watcher_minus_put_in"]) < 1.0
    assert got["said"]["watcher"]["up"] is False
    assert set(got["clocks"]) == {"wall", "monotonic"}


def test_shared_path_lost_leaves_both_readers_blind_at_once(tmp_path):
    """Intention: with the shared path gone, both readers read nothing - the failure mode is logged as blind."""
    got = stall_trial.shared_path(tmp_path / "b")
    assert got["mode"] == {"runner": "blind", "watcher": "blind"}
    assert got["both_blind_same_moment"] is True


def test_beat_period_is_the_code_number_marked_paper():
    """Intention: the beat period is the watcher's own constant, and says it is on paper, not measured."""
    got = stall_trial.beat_period()
    assert (got["look_every_seconds"], got["stale_seconds"], got["basis"]) == (LOOK_EVERY, STALE, "paper")


def test_one_synthetic_record_is_kept(tmp_path):
    """Intention: a run keeps one line saying synthetic, with the three residuals in order."""
    stall_trial.run(tmp_path, 600.0)
    lines = (tmp_path / "diagnostics" / "stall_trials.jsonl").read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[-1])
    assert record["synthetic"] is True
    assert [r["residual"] for r in record["residuals"]] == ["both_stale", "shared_path", "beat_period"]
