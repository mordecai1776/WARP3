# WARP3/warp2/work/side/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/__init__.py
#  Used by   : warp2/work/loop.py (Loop.run takes the side steps' turns).
#  Uses      : warp2/work/side/turns.py.
#  Description:
#    The side steps: the learning and making the machine does between passes
#    (images, games, code, logic, the fleet test, proofs, the Eye, the
#    training web). Each is one small class and one guarded action.
#  User intention (Andrew, 2026-09-18):
#    "First we need to make sure all of the parts are hooked up inside of it."
#    These steps were running in a hand-made loop in run.py, outside the one
#    guarded pathway, with no journal entry, no deadline and no stop check.
#    Here each one goes through the same door as everything else.
# ============================================================================
from warp2.work.side.turns import SideTurns

__all__ = ["SideTurns"]
