# WARP2/projects/behemoth_eye/eye/tests/test_self_training_leaves_pairs_on_disk.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_self_training_leaves_pairs_on_disk.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/training/stages.py (self_train),
#              eye/concepts.py (ConceptPair's deferred load).
#  Description:
#    Growth's self-training reads only the pairs already in memory; a pair
#    still on disk is not loaded just to find it has nothing set aside.
#  User intention (Andrew): the Eye grows to many concepts on one card; only
#    what is used is loaded. 2026-10-09, "ok lets get it done" — fix 4.9 of
#    claude/warp2_fix_plan_2026_10_09.md (check C9: growth loaded every
#    saved pair back into memory).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.training.stages import self_train  # noqa: E402


def test_a_pair_on_disk_stays_there():
    """Intention: the deferred loader is never called by self-training."""
    eye = Eye(slots=4, device="cpu")
    concept = eye.concepts.add_synthetic("cat", "a test")
    loads = []
    object.__setattr__(concept, "pair", None)
    object.__setattr__(concept, "_pair_loader", lambda: loads.append(1))
    self_train(eye)
    assert loads == []
