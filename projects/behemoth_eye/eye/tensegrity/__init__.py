# WARP3/projects/behemoth_eye/eye/tensegrity/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tensegrity/__init__.py
#  Used by   : eye/eye.py (train_set, learn_raw), eye/warp_eye.py (parts),
#              eye/tests.
#  Uses      : tensegrity/{counts,trainable,influence,level,groups,objective,
#              field_map,trainer}.py.
#  Description:
#    Tensegrity training: learning from small sets by measuring how training
#    on each example (and each group) pulls every other, at 1, 2, 3, 5, 10,
#    20 ... trains, until the pattern is clear, then training all of them to
#    one level with the weights that knowledge gives, and keeping the best.
#  User intention (Andrew, 2026-09-19): see claude/tensegrity_training.md.
#    "The point is to get a knowledge of how and what trains to the desired
#    goal. It will of course take the best that will do so."
# ============================================================================
"""Tensegrity training."""
from __future__ import annotations

from .field_map import InfluenceMap
from .trainable import PairTrainable
from .trainer import Tensegrity

__all__ = ["InfluenceMap", "PairTrainable", "Tensegrity"]
