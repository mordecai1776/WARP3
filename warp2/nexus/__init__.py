# WARP3/warp2/nexus/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/nexus/__init__.py
#  Used by   : warp2/work/side/share.py (FamilyHere), warp2/nexus/tests/.
#  Uses      : warp2/nexus/{levels,family,control,coins,here}.py.
#  Description:
#    Levels of control between machines, and the families they belong to
#    (BUILD_LOG 1159). Every machine has a standing — its family and its
#    level — said in a certificate its family's owner key signed. The
#    standings decide who may direct whom and who serves whom, and the coin
#    record keeps two kinds: internal coins for work inside one family, which
#    never leave it, and external coins for work between families — so a
#    family never pays itself.
#  User intention (Andrew, 2026-11-04 00:01): "First we need to make sure the
#    system recognizes levels of control. The nexuses should be able to layer
#    in levels. We need to make sure that with this set up we don't have the
#    system pay itself for what it has done for itself. So we need to get that
#    in there so all within the same family it dose not produce coins and just
#    dose so between nexus families." 00:03: "Basically we need internal
#    coins and external coins".
# ============================================================================
"""Levels of control, families, and internal and external coins."""
from __future__ import annotations

from warp2.nexus.coins import EXTERNAL, INTERNAL, CoinRecord
from warp2.nexus.control import may_direct, serves
from warp2.nexus.family import FamilyKey, standing_of
from warp2.nexus.here import FamilyHere
from warp2.nexus.levels import GOLEM, PERSONAL, Standing, level_named

__all__ = ["CoinRecord", "EXTERNAL", "INTERNAL", "FamilyHere", "FamilyKey", "GOLEM", "PERSONAL", "Standing",
           "level_named", "may_direct", "serves", "standing_of"]
