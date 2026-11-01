# WARP2/projects/behemoth_eye/eye/replay.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/replay.py
#  Used by   : eye/warp_eye.py (WarpEye.keep, train_pending, save, replay).
#  Uses      : stdlib random.
#  Description:
#    Each part's replay store: a fair sample of the examples that have left
#    its kept set — let go once training stopped moving them, or pushed out
#    by newer ones. A training turn teaches some of them beside the new
#    examples, so new learning does not wipe out old. The store holds as many
#    as the most the part has held in its kept set at once (its room), and
#    every example that left has the same chance to be in it (reservoir
#    sampling).
#  User intention (Andrew): never throw concepts away; keep learning without
#    losing what was learned. 2026-10-09, "ok lets get it done" — fix 4.7 of
#    claude/warp2_fix_plan_2026_10_09.md. Method: experience replay for
#    continual learning (Rolnick et al. 2019, arXiv 1811.11682); reservoir
#    sampling (Vitter 1985, Algorithm R).
# ============================================================================
"""Old examples kept and taught again beside new ones."""
from __future__ import annotations

import random


class Replay:
    """Per part: the sampled examples, how many have left in all, and the room."""

    def __init__(self, kept: dict | None = None) -> None:
        """Intention: brought back as saved; nothing saved is an empty store."""
        self.parts: dict = {}
        for part, held in (kept or {}).items():
            self.parts[str(part)] = {"items": list(held.get("items") or []),
                                     "left": int(held.get("left", 0)),
                                     "room": int(held.get("room", 0))}

    def let_go(self, part: str, item: tuple, room: int, rng=random) -> None:
        """One example that left the kept set, offered to the store.

        Intention: the room only grows — to the most the part has held at
        once — so a part that once held many keeps a store to match. Below
        the room every example is kept; past it, the n-th to leave replaces a
        random one with chance room / n, so every one has the same chance.
        """
        held = self.parts.setdefault(str(part), {"items": [], "left": 0, "room": 0})
        held["room"] = max(int(held["room"]), int(room))
        held["left"] += 1
        if len(held["items"]) < held["room"]:
            held["items"].append(item)
            return
        place = rng.randrange(held["left"])
        if place < held["room"]:
            held["items"][place] = item

    def beside(self, part: str, count: int, rng=random) -> list:
        """Intention: up to `count` stored examples, drawn evenly, to teach beside as many new ones."""
        items = self.items(part)
        return rng.sample(items, min(int(count), len(items))) if count > 0 else []

    def items(self, part: str) -> list:
        """Intention: every example the part's store holds now."""
        return list((self.parts.get(str(part)) or {}).get("items") or [])

    def kept(self) -> dict:
        """Intention: enough to carry on exactly where it was after a restart."""
        return {part: dict(held) for part, held in self.parts.items()}
