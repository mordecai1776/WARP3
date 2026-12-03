# WARP3/warp2/share/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/__init__.py
#  Used by   : warp2/work/side/share.py (ShareStep), warp2/share/tests/.
#  Uses      : warp2/share/{home,sides_view,feed,trust}.py.
#  Description:
#    The public side shared between machines (BUILD_LOG 1155). Each machine
#    writes its public facts, in the order they were written, into its own
#    feed in the share folder; each machine reads every other machine's feed
#    from where it got to and takes in what it lacks. The fact lane only
#    grows, and a fact's key is the hash of what it says, so machines that
#    take each other's facts end with the same public graph. Zero trust
#    (BUILD_LOG 1156): every chunk is signed by its machine's own key, and
#    only machines trusted by their key's fingerprint are read.
#  User intention (Andrew, 2026-11-03 22:17): "the seed should get all the
#    public and all of the ones connected should have the same updating public
#    kg ... Those parts should always be trying to improve those shared parts
#    together. So there needs to a lot of communication."
# ============================================================================
"""The public side, shared between machines."""
from __future__ import annotations

from warp2.share.feed import FeedReader, FeedWriter
from warp2.share.home import ShareHome
from warp2.share.sides_view import ShareSides
from warp2.share.trust import MachineKey, Peers, undo_from

__all__ = ["FeedReader", "FeedWriter", "MachineKey", "Peers", "ShareHome", "ShareSides", "undo_from"]
