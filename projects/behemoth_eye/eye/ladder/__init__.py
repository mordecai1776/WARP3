# WARP2/projects/behemoth_eye/eye/ladder/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/ladder/__init__.py
#  Used by   : eye/eye.py, eye/adapters.py, eye/tags.py, eye/cascade.py,
#              ladder/tests.
#  Uses      : ladder/{values,levels,looks,glimpse}.py.
#  Description:
#    How the Eye reads data without cutting it or bounding it: exact value
#    rungs (as deep as each value needs), smooth levels (as many as the size
#    gives), and looks that can sit anywhere at any closeness, read through
#    a soft window.
#  User intention (Andrew, 2026-09-19):
#    "we need much more complex solutions for that that work a higher level
#    of the data" — clean, adaptive and smooth, with the data's own size and
#    precision as the only limits.
# ============================================================================
"""The ladder: exact rungs, smooth levels, soft looks."""
from __future__ import annotations

from .glimpse import glimpse, glimpse_width, place, place_width
from .levels import Levels
from .looks import Look, children, first_look, is_hidden_place, is_single_place
from .values import ValueLadder

__all__ = ["Levels", "Look", "ValueLadder", "children", "first_look", "glimpse",
           "glimpse_width", "is_hidden_place", "is_single_place", "place", "place_width"]
