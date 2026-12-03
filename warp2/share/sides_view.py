# WARP3/warp2/share/sides_view.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/sides_view.py
#  Used by   : warp2/share/feed.py (FeedWriter — only the public leaves).
#  Uses      : warp2/graph_play/sides.py (side_by_kind, PUBLIC, SIDE).
#  Description:
#    Which facts are public, asked millions of times without asking the store
#    millions of times. The things whose side was said (the "side" attribute)
#    are read once; every other thing's side is its kind's (sides.py
#    side_by_kind, the rule Andrew chose 2026-11-03). A fact is public only
#    when both its ends are — the same rule Sides.sees_fact keeps.
#  User intention (Andrew, 2026-11-03 22:17): "The kg should have been
#    separated out into public and private parts and the seed should get all
#    the public". (BUILD_LOG 1155.)
# ============================================================================
"""The graph's public side, read quickly enough to filter the whole lane."""
from __future__ import annotations

from warp2.graph_play.sides import OWNER, PUBLIC, SIDE, side_by_kind


class ShareSides:
    """Whether a fact may leave this machine."""

    def __init__(self, said: dict, owner: str = OWNER) -> None:
        """Intention: the sides said for things (subject -> side), and whose graph this is."""
        self.said, self.owner = dict(said), owner

    @classmethod
    def of(cls, store, owner: str = OWNER) -> "ShareSides":
        """Intention: the sides said in the store now, read once."""
        rows = store.attributed(SIDE) if hasattr(store, "attributed") else [
            (f["subject"], f.get("value")) for f in store.current(attr=SIDE)]
        return cls({str(subject): str(value or "").strip('"') for subject, value in rows}, owner)

    def side_of(self, subject) -> str:
        """Intention: what is said for a thing, else what its kind says."""
        subject = str(subject)
        return self.said[subject] if subject in self.said else side_by_kind(subject, self.owner)

    def public(self, fact: dict) -> bool:
        """Intention: a fact is public only when its subject is, and its object too when it has one."""
        if not fact or self.side_of(fact.get("subject", "")) != PUBLIC:
            return False
        return not fact.get("object") or self.side_of(fact["object"]) == PUBLIC
