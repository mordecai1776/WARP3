# WARP3/projects/behemoth_eye/eye/tests/test_raw_training_keeps_to_its_time.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_raw_training_keeps_to_its_time.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (Eye.learn_raw, train_set, block_set).
#  Description:
#    A raw concept is trained within the time its turn gives it; out of time,
#    it is taught as one weighted block, so the turn still teaches and ends.
#  User intention (Andrew, 2026-09-20): "we just need to have it go on for
#    less time". 2026-10-09, "ok lets get it done" — fix 4.9 of
#    claude/warp2_fix_plan_2026_10_09.md (check C6: no time limit).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402


def test_the_turns_time_reaches_the_training_and_running_out_is_a_block():
    """Intention: the seconds are handed down; out of time, a weighted block is taught instead."""
    from behemoth_eye.eye.tensegrity.trainable import TrainingBudgetExpired
    eye = Eye(slots=4, device="cpu")
    taken = eye.heads.take("picture", np.zeros((3, 16, 16), np.uint8), Metadata("picture"))
    given = []

    def out_of_time(name, pieces, **k):
        given.append(k.get("seconds"))
        raise TrainingBudgetExpired()
    eye.train_set = out_of_time
    eye.block_set = lambda name, pieces, made=0: {"goal_before": 1.0, "goal_after": 0.5, "rounds": 0}
    said = eye.learn_raw("square", taken, "a test", seconds=2.5)
    assert given == [2.5] and said["rounds"] == 0
