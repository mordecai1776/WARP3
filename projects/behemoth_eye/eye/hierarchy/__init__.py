# WARP3/projects/behemoth_eye/eye/hierarchy/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hierarchy/__init__.py
#  Used by   : eye/eye.py, eye/keeping.py, eye/tests.
#  Uses      : eye/hierarchy/{hierarchy,tree,split,placing,influence,
#              rebuild,node_pairs,summary}.py.
#  Description:
#    The Eye's hierarchy: groups that arise from the relations, cut in two
#    while each cut is proven, a hidden pair for each group (one side "is",
#    the other "is not"), every token and tag placed in it, and influence
#    traced back — all grown by need.
#  User intention (Andrew, 2026-09-25): "We should probably build in a true
#    hierarchy system into the eye to handle all of this easier".
# ============================================================================
"""The Eye's hierarchy."""
from __future__ import annotations

from .hierarchy import Hierarchy
from .influence import lifts, trace
from .placing import fitted, place, spreads
from .rebuild import Rebuild
from .split import gain_of, modularity, split
from .summary import summary
from .tree import Node, TreeBuilder, carry_over, jaccard

__all__ = ["Hierarchy", "Node", "Rebuild", "TreeBuilder", "carry_over", "fitted", "gain_of", "jaccard",
           "lifts", "modularity", "place", "split", "spreads", "summary", "trace"]
