# WARP2/projects/behemoth_eye/eye/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/__init__.py
#  Used by   : whatever uses the Eye (the WARP, when it is wired in); eye/tests.
#  Uses      : eye/eye.py, heads/.
#  Description:
#    The Eye, rebuilt from claude/eye_build_plan.md and eye_design_rules.md:
#    modality heads, the ladder, adapters, the continual activation loop
#    with concept and hidden pairs tagging smaller parts into the
#    competitive prime space, the master pair, and the action system that
#    mirrors it. Every network is a pair of pop networks.
#  User intention (Andrew, 2026-09-19):
#    "build out the eye ... We will start with the modality heads." "ok I
#    think we can get the main thing built."
# ============================================================================
"""The Eye."""
from __future__ import annotations

from .eye import Eye, Seen
from .heads import Heads, Metadata, Origin, Shape, Taken

__all__ = ["Eye", "Heads", "Metadata", "Origin", "Seen", "Shape", "Taken"]
