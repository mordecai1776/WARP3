# WARP2/projects/behemoth_eye/eye/growth/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/growth/__init__.py
#  Used by   : eye/eye.py (Eye.grow), eye/keeping.py, eye/tests.
#  Uses      : growth/{measure,fork,cycle,gaps,retire,meta}.py.
#  Description:
#    How the Eye grows as a whole: gaps are found, every change is tried
#    through the creation cycle (fork, change, measure on held-back pieces,
#    keep or undo, receipt), pairs are retired or merged by their family's
#    rules, and meta pairs move the Eye's settings from evidence.
#  User intention (Andrew, 2026-09-19):
#    "This will all grow out with the growth things for it laid out in the
#    knowledge for the eye." "Then lets get it all built".
# ============================================================================
"""Growth of the Eye as a whole."""
from __future__ import annotations

from .cycle import CreationCycle
from .gaps import find_gaps
from .meta import MetaPairs

__all__ = ["CreationCycle", "MetaPairs", "find_gaps"]
