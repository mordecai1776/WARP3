# WARP2/projects/behemoth_eye/pairs/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/__init__.py
#  Used by   : the Eye (projects/behemoth_eye/eye) — every network in it — and
#              the tests in this folder.
#  Uses      : pop_source, fronts, targets, pop_net, pop_pair.
#  Description:
#    The pop-network pair every network of the Eye is made of: two separate
#    pop networks, one trained normally, one trained on the inverse. (The
#    stand-in pair book and picture pairs that took the Eye's place for a
#    day are archived in archive/2026-09-19_stand_in_pairs/.)
#  User intention (Andrew, 2026-09-19):
#    "rip all the eye parts out except for the project and we will replace it
#    by positive and negative popup networks (one trained normally and one
#    trained on the inverse.) For every task and one pair trained on
#    everything. That will serve for now and those will take the eyes place
#    for now. Then we you and me will build out the fucking eye to a working
#    state."
#    "There should be no gate between them they are two separate networks to
#    give a better resolution by having a network trained normally and one
#    it inverse."
# ============================================================================
"""Pairs of pop networks: one trained normally, one on the inverse."""
from __future__ import annotations

from .pop_pair import PopPair

__all__ = ["PopPair"]
