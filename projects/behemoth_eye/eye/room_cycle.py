# WARP3/projects/behemoth_eye/eye/room_cycle.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/room_cycle.py
#  Used by   : projects/behemoth_eye/eye/keeping.py (release, the deferred
#              load, make_room); its counts ride keeping.ROOM onto the save
#              line (save_phases.ReadsSinceSave);
#              projects/behemoth_eye/eye/tests/test_the_room_cycle_is_measured.py.
#  Uses      : nothing outside the standard library.
#  User intention: measure and store only; never supply training input or direction.
#  Description:
#    BUILD_LOG 2968 (2026-12-15; Muse 3803): before any fix to the pairs'
#    coming and going, measure the cycle itself - how many distinct pairs
#    this process read back, how many times a pair it had let go was read
#    back again, and how many pairs were in memory when room had to be made
#    (the card's size, counted in pairs). Measured 2026-12-15: one teach
#    step's child read back 44,305 pairs in 1 h 42 min against 14,844 kept
#    pairs; whether that is a company too big for the room or the same few
#    coming and going could not be told. These three numbers tell it.
#    BUILD_LOG 2970 (Muse 3807: "how many held pairs were company versus
#    parts, apart?"): each read is also counted by why it was read - "part"
#    (the tree of parts under a concept), "company" (the hierarchy's
#    company), "own" (any other read) - set by eye.Eye._company_in.
# ============================================================================
from __future__ import annotations

from contextlib import contextmanager


class RoomCycle:
    """Which pairs this process read back and let go, and how many were in memory when room was made."""

    def __init__(self, room: dict) -> None:
        """Intention: the counts are written into keeping's ROOM dict, so the save line carries them beside read_back."""
        self.room = room
        self.read: set = set()
        self.let_go: set = set()
        self.kind = "own"
        self.read_by_kind: dict = {}

    @contextmanager
    def reading_as(self, kind: str):
        """Intention (BUILD_LOG 2970; Muse 3807): reads inside this block count under `kind` (part or company)."""
        before, self.kind = self.kind, str(kind)
        try:
            yield self
        finally:
            self.kind = before

    def note_let_go(self, name: str) -> None:
        """Intention: a pair let go is remembered, so reading it back later counts as a read again."""
        self.let_go.add(name)

    def note_read(self, name: str) -> None:
        """Intention: a pair read back - distinct pairs counted, and a read of one let go before counted apart."""
        if name in self.let_go:
            self.room["read_again"] = self.room.get("read_again", 0) + 1
            again = self.room.setdefault("read_again_by_kind", {})
            again[self.kind] = again.get(self.kind, 0) + 1
        self.read.add(name)
        self.room["distinct_read_back"] = len(self.read)
        # Intention (BUILD_LOG 2970): distinct pairs by why they were read; one pair can be read as more than one kind.
        self.read_by_kind.setdefault(self.kind, set()).add(name)
        self.room["distinct_by_kind"] = {kind: len(names) for kind, names in self.read_by_kind.items()}

    def note_full(self, resident: int) -> None:
        """Intention: how many pairs were in memory when room had to be made - the latest such count."""
        self.room["resident_when_full"] = int(resident)
