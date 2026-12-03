# WARP3/warp2/store/small_kg/cache.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/cache.py
#  Used by   : warp2/store/small_kg/{pack,names}.py.
#  Uses      : psutil when it is there (the machine's free memory).
#  Description:
#    WHAT WAS JUST UNFOLDED, KEPT A WHILE. A part of the small KG is unfolded
#    when a question needs it; the parts used most lately stay unfolded so the
#    next question about the same things does not unfold them again. How much
#    stays is not a set number: it is a share of the memory the machine has
#    free, looked at again as parts come and go, so the KG takes less when the
#    machine has less (Andrew: adaptive, not hard limits). The least lately used
#    part goes first.
#  User intention (Andrew, 2026-11-15 13:24): "It should unfold parts of that as
#    needed as it's going, so everything's in its smallest form until it's
#    about to be used."
# ============================================================================
"""Unfolded parts kept while memory allows, least lately used let go first."""
from __future__ import annotations

import threading
from collections import OrderedDict

# Intention: the share of the machine's free memory unfolded parts may hold, and how many parts come and go between
# looks at it - a look costs a system call, so it is not made for every part.
SHARE = 0.08
LOOK_EVERY = 64


def free_bytes() -> int:
    """Intention: the memory the machine has free now (a guess of 1 GB where it cannot be asked)."""
    try:
        import psutil
        return int(psutil.virtual_memory().available)
    except (ImportError, OSError):  # fault: ok no way to ask; a middling guess keeps the cache working
        return 1 << 30


class Unfolded:
    """Intention: parts by key, with what each weighs; the least lately used let go when the room is used."""

    def __init__(self, share: float = SHARE) -> None:
        """Intention: empty, holding at most `share` of the machine's free memory (looked at again as it goes)."""
        self.share = float(share)
        self._parts: OrderedDict = OrderedDict()
        self._held = 0
        self._room = max(1 << 24, int(free_bytes() * self.share))
        self._since_look = 0
        self._lock = threading.Lock()
        self.asked = 0
        self.unfolded = 0

    def get(self, key, make):
        """Intention: the part for `key`, made (unfolded) by `make()` -> (part, bytes) only when it is not held."""
        with self._lock:
            self.asked += 1
            found = self._parts.get(key)
            if found is not None:
                self._parts.move_to_end(key)
                return found[0]
        part, weight = make()
        with self._lock:
            self.unfolded += 1
            if key not in self._parts:
                self._parts[key] = (part, int(weight))
                self._held += int(weight)
            self._since_look += 1
            if self._since_look >= LOOK_EVERY:
                self._room = max(1 << 24, int((free_bytes() + self._held) * self.share))
                self._since_look = 0
            while self._held > self._room and len(self._parts) > 1:
                _key, (_part, gone) = self._parts.popitem(last=False)
                self._held -= gone
        return part

    def forget(self) -> None:
        """Intention: every part let go (the files under them changed)."""
        with self._lock:
            self._parts.clear()
            self._held = 0
