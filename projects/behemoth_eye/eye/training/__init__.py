# WARP2/projects/behemoth_eye/eye/training/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/training/__init__.py
#  Used by   : eye/growing.py, eye/warp_eye.py, eye/tests.
#  Uses      : training/stages.py.
#  Description:
#    Training the Eye in the stages Andrew named: each pair on its own, then
#    with the master, then as dependency units — plus teaching at places,
#    teaching "nothing here", and self-training from the negative side.
#    First version; its open points are in training/NOTES.md.
#  User intention (Andrew, 2026-09-19):
#    "The concept pairs and the action pairs will be trained independently
#    then with the master and when a concept forms dependencies from the
#    activation system when they are trained that unit will be used and
#    trained the same will be the case for the action ones."
# ============================================================================
"""Training the Eye."""
from __future__ import annotations

from .stages import (align_heads, self_train, teach_at, teach_master, teach_nothing, teach_unit,
                     train_with_master)

__all__ = ["align_heads", "self_train", "teach_at", "teach_master", "teach_nothing", "teach_unit",
           "train_with_master"]
