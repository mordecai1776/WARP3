# WARP2/warp2/parts/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/parts/__init__.py
#  Used by   : warp2/models/roster.py (hands the worker a PartsBuilder).
#  Uses      : warp2/parts/builder.py.
#  Description:
#    Doing a task in its smallest parts. A file is not asked for whole: its
#    outline, its header, its imports and every function are parts, and each
#    part is done by the smallest thing that can do it — code where code
#    knows the answer, a model for one function at a time where it does not.
#  User intention (Andrew, 2026-09-18):
#    "it should also be trying to do every part of a task with smaller or
#    simpler parts." Chosen: per part of the file; file work first, as one
#    general parts system other steps can join later.
# ============================================================================
from warp2.parts.builder import PartsBuilder

__all__ = ["PartsBuilder"]
