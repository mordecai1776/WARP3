# WARP3/projects/behemoth_eye/pairs/ability_probe.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/ability_probe.py
#  Used by   : pairs/pop_net.py (fed every batch), pairs/task_guard.py (an
#              edit's effect on ability is measured on these batches).
#  Uses      : (stdlib) collections, random.
#  Description:
#    The batches a pop network's ability is measured on: the most recent
#    ones, and an even sample of everything it has ever been taught (a
#    reservoir — every batch seen so far has the same chance to be in it). So
#    "does as well" means as well on what it was taught long ago as on what
#    it was taught just now — an edit cannot buy the present with the past.
#  User intention (Andrew, 2026-10-01): "the ability should be the measure".
#    (2026-09-25) "nothing the warp does is ever just thrown away".
# ============================================================================
"""What a pop network's ability is measured on: the recent past and an even sample of all of it."""
from __future__ import annotations

import random
from collections import deque

# Intention: how many batches each half holds. A painter batch is one level of
# one picture, so 8 recent is under two pictures and 8 sampled is a spread over
# everything seen; together trying an edit stays a few milliseconds.
EACH = 8


class AbilityProbe:
    """Recent batches plus a reservoir sample of every batch ever seen."""

    def __init__(self, each: int = EACH, seed: int = 0) -> None:
        """Intention: empty; the sample's draws are seeded so a run can be repeated."""
        self.each = int(each)
        self.recent: deque = deque(maxlen=self.each)
        self.sample: list = []
        self.seen = 0
        self.draw = random.Random(seed)

    def add(self, entry) -> None:
        """Intention: every batch goes to the recent half; it replaces a sampled one with chance each/seen (reservoir sampling), so every batch ever seen is equally likely to be held."""
        self.recent.append(entry)
        self.seen += 1
        if len(self.sample) < self.each:
            self.sample.append(entry)
            return
        place = self.draw.randrange(self.seen)
        if place < self.each:
            self.sample[place] = entry

    def batches(self) -> list:
        """Intention: both halves, each batch once."""
        out, ids = [], set()
        for entry in list(self.recent) + self.sample:
            if id(entry) not in ids:
                ids.add(id(entry))
                out.append(entry)
        return out

    def __len__(self) -> int:
        """Intention: how many distinct batches ability can be measured on now."""
        return len(self.batches())
