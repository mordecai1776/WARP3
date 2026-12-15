# WARP3/projects/behemoth_eye/eye/tests/test_the_learned_order_is_kept_across_a_load.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_learned_order_is_kept_across_a_load.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye.save, Eye.load); eye/loops.py (OrderBook); eye/keeping.py (restored).
#  Description:
#    Which pair goes first, learned (eye/loops.py OrderBook), is still known after the Eye is saved and loaded
#    (BUILD_LOG 2951). Checked for both loops: the order recorded before the save is the order after the load.
#    Before, restored() put the order books back and then made both loops new, so each load forgot them.
#  User intention (Andrew, 2026-10-28 18:27): "We also need to make sure that they're running in the proper order
#    to gain the maximum efficiency, or rerunning if needed".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402


def test_the_order_each_loop_learned_is_there_after_a_load(tmp_path):
    """Intention: two cascades recorded for one pair on each side; saved and loaded, each side's book says the
    same."""
    eye = Eye(slots=2, device="cpu")
    eye.concept_cycle.order.record("first seen", 3)
    eye.concept_cycle.order.record("first seen", 5)
    eye.action_cycle.order.record("first done", 2)
    eye.save(tmp_path / "eye.pt")
    back = Eye.load(tmp_path / "eye.pt", device="cpu")
    assert back.concept_cycle.order.kept() == eye.concept_cycle.order.kept()
    assert back.action_cycle.order.kept() == eye.action_cycle.order.kept()
    assert back.concept_cycle.order.mean("first seen") == 4.0 and back.action_cycle.order.mean("first done") == 2.0
