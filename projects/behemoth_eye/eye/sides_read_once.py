# WARP3/projects/behemoth_eye/eye/sides_read_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/sides_read_once.py
#  Used by   : eye/concept_cycle.py (sides_of - asks here first), eye/eye.py (Eye.piece_rows and Eye.lesson - ask
#              here first, BUILD_LOG 2623), eye/tests/test_a_clips_rows_are_read_once_for_all_its_smaller_things.py.
#              (BUILD_LOG 2697: BuildUp, which opened one for a clip's smaller things, is retired; a SidesOnce is
#              open only where a caller opens one.)
#  Uses      : numpy (bytes of what is kept); psutil (free memory, when there is one).
#  Description:
#    A PIECE'S SIDES BUILT ONCE WHILE ONE JOB TEACHES THEM OVER AND OVER. A clip's smaller things (its web tags)
#    are each taught on the same pieces, one concept after another. Each lesson built every piece's sides again
#    (its value ladder and levels) - the same work, once per smaller thing. Measured 2026-12-04 07:13-07:49 UTC:
#    a picture turn sat 36 minutes in BuildUp.teach, 17 of 19 stack dumps there and 9 of them inside sides_of
#    building ladders. While a SidesOnce is open, a piece's sides are built the first time and handed out again
#    (a fresh dict each time, so a caller adding to it changes nothing kept). Closed, nothing is kept. The piece is
#    held while open, so its id names it and no other.
#    KEPT ONLY WITHIN ROOM (BUILD_LOG 2620): what is kept is counted in bytes and held to a share of the machine's
#    free memory (read once, when the first piece is kept; step_room.SHARE of it). A piece whose sides do not fit
#    is built and handed out but not kept (as before 2617). Measured 2026-12-04 10:47 UTC: learn_videos kept every
#    frame's ladders (2 x 3594 x 3594 sides) and died at 1.3 GB free with MemoryError.
#    ROWS AND LESSONS TOO (BUILD_LOG 2623): a piece's rows (Eye.piece_rows, read whole with no part) and its lesson
#    reading (Eye.lesson) depend only on the piece, not on the concept taught, and were still made again for each
#    smaller thing - measured 2026-12-04 10:56-11:16 UTC: 7 of 11 stack samples of a 22-minute picture turn inside
#    piece_rows/lesson (token_layer, looks_seen). While open, each is made once and handed out again, within the
#    same room.
#    FIRST READS GO FIRST (BUILD_LOG 2723): a measure's first read of a piece (eye/first_read.py: a few KB) is kept
#    ahead of whole sides (MB to GB): when it does not fit, whole sides kept earlier are let go, oldest first, to
#    make way. Whole sides can be built again; a first read let go would mean building them again on every score.
#    THE WORK SAVED IS COUNTED (BUILD_LOG 2725): every SidesOnce in the process adds to one tally - for each kind
#    (whole sides, made rows/lessons, first reads) how many were built, handed out again, not kept, let go - so a
#    step's receipt can say whether a piece was built once or again on every score (Muse 3228: the build count is
#    what proves a faster lesson came from 2723 and not from somewhere else).
#    COUNTED ALL THE WAY DOWN (BUILD_LOG 2712): bytes_of looked only 4 steps deep, and a real Side keeps its
#    ladder's and levels' arrays 5-6 steps down, so built sides counted 0 bytes and the room never filled.
#  User intention (Andrew, 2026-10-02): "one would be enough" (a piece is read once and the reading handed to each
#    lesson); (2026-10-02) "long waits for a possible failure are not acceptable".
# ============================================================================
"""While open, each piece's sides are built once and handed to every lesson that reads it."""
from __future__ import annotations

import numpy as np

# Intention: the share of free memory kept sides may take (step_room.SHARE; read here without torch).
SHARE = 0.5

# Intention: the open ones, innermost last; empty is the usual way (built every time, as before).
_OPEN: list = []


class ReadOnceTally:
    """Intention (BUILD_LOG 2725): what every SidesOnce in this process did, by kind - counts only, never reset,
    so a step reads it before and after and says the difference."""

    KINDS = ("sides", "made", "first")
    WHATS = ("built", "handed", "not_kept", "let_go")

    def __init__(self) -> None:
        """Intention: nothing counted yet."""
        self.counts = {kind: dict.fromkeys(self.WHATS, 0) for kind in self.KINDS}

    def add(self, kind: str, what: str) -> None:
        """Intention: one more of `what` for `kind`."""
        self.counts[kind][what] += 1

    def now(self) -> dict:
        """Intention: a copy of the counts as they stand."""
        return {kind: dict(each) for kind, each in self.counts.items()}

    @staticmethod
    def since(before: dict, after: dict) -> dict:
        """Intention: what was counted between two readings of `now`."""
        return {kind: {what: after[kind][what] - before.get(kind, {}).get(what, 0) for what in after[kind]}
                for kind in after}


# Intention (BUILD_LOG 2725): the one tally of this process.
TALLY = ReadOnceTally()


def tally() -> dict:
    """Intention (BUILD_LOG 2725): the process's counts as they stand, for a step to read before and after."""
    return TALLY.now()


class SidesOnce:
    """Intention: a span of work inside which a piece's sides are built once."""

    def __init__(self, room_bytes: int | None = None) -> None:
        """Intention: nothing kept yet; `built` and `handed` say how much work was saved, `not_kept` how many
        pieces did not fit. `room_bytes` is the room for kept sides; None reads it when the first piece is kept."""
        self.kept: dict = {}
        self.built = 0
        self.handed = 0
        self.not_kept = 0
        self.kept_bytes = 0
        self.room_bytes = room_bytes
        # Intention (BUILD_LOG 2723): the bytes each kept thing was counted at, so whole sides can be let go.
        self.sizes: dict = {}

    def __enter__(self) -> "SidesOnce":
        """Intention: from now, sides_of asks here first."""
        _OPEN.append(self)
        return self

    def __exit__(self, *_exc) -> bool:
        """Intention: closed, nothing is kept; an error goes on up."""
        if self in _OPEN:
            _OPEN.remove(self)
        self.kept.clear()
        self.sizes.clear()
        self.kept_bytes = 0
        return False

    def _room(self) -> int:
        """Intention: the room for kept sides - a share of the machine's free memory, read once; no reading, no room."""
        if self.room_bytes is None:
            self.room_bytes = int(_machine_free() * SHARE)
        return self.room_bytes

    def read(self, taken, alongside: bool, prefix: str, build) -> dict:
        """Intention: this piece's sides - built the first time, handed out again after, as a fresh dict."""
        key = (id(taken), bool(alongside), str(prefix))
        held = self.kept.get(key)
        if held is None or held[0] is not taken:
            held = (taken, build(taken, alongside, prefix))
            self.built += 1
            TALLY.add("sides", "built")
            size = bytes_of(held[1])
            if self.kept_bytes + size <= self._room():
                self.kept[key] = held
                self.sizes[key] = size
                self.kept_bytes += size
            else:
                self.not_kept += 1
                TALLY.add("sides", "not_kept")
        else:
            self.handed += 1
            TALLY.add("sides", "handed")
        return dict(held[1])

    def made(self, taken, kind: str, make):
        """Intention (BUILD_LOG 2623): what `make` makes of this piece (its rows, its lesson) - made the first time
        and handed out again after, kept only within the same room as the sides; a dict is handed out fresh."""
        key = (id(taken), "made", str(kind))
        held = self.kept.get(key)
        if held is None or held[0] is not taken:
            held = (taken, make(taken))
            self.built += 1
            TALLY.add("made", "built")
            size = bytes_of(held[1])
            if self.kept_bytes + size <= self._room():
                self.kept[key] = held
                self.sizes[key] = size
                self.kept_bytes += size
            else:
                self.not_kept += 1
                TALLY.add("made", "not_kept")
        else:
            self.handed += 1
            TALLY.add("made", "handed")
        return dict(held[1]) if isinstance(held[1], dict) else held[1]

    def first(self, taken, make):
        """Intention (BUILD_LOG 2723): a piece's first read (eye/first_read.py) - made the first time and handed out
        again after; kept within the same room, and whole sides kept earlier are let go (oldest first) to make way."""
        key = (id(taken), "first")
        held = self.kept.get(key)
        if held is not None and held[0] is taken:
            self.handed += 1
            TALLY.add("first", "handed")
            return held[1]
        held = (taken, make(taken))
        self.built += 1
        TALLY.add("first", "built")
        size = bytes_of(held[1])
        self._make_way(size)
        if self.kept_bytes + size <= self._room():
            self.kept[key] = held
            self.sizes[key] = size
            self.kept_bytes += size
        else:
            self.not_kept += 1
            TALLY.add("first", "not_kept")
        return held[1]

    def _make_way(self, size: int) -> None:
        """Intention (BUILD_LOG 2723): whole sides kept (keys with a bool second part), oldest first, let go until
        `size` more bytes fit the room or none are left; first reads and made rows stay."""
        for key in [k for k in self.kept if isinstance(k[1], bool)]:
            if self.kept_bytes + size <= self._room():
                return
            self.kept.pop(key, None)
            self.kept_bytes -= self.sizes.pop(key, 0)
            TALLY.add("sides", "let_go")


def open_here():
    """Intention (BUILD_LOG 2706): a span inside which a piece's sides are built once - the one already open when
    there is one (so an outer span keeps its pieces for every look inside it), else a new SidesOnce."""
    if _OPEN:
        from contextlib import nullcontext
        return nullcontext(_OPEN[-1])
    return SidesOnce()


def made_once(taken, kind: str, make):
    """Intention (BUILD_LOG 2623): what `make` makes of a piece, from the innermost open SidesOnce, or made now when
    none is open (as before)."""
    if not _OPEN:
        return make(taken)
    return _OPEN[-1].made(taken, kind, make)


def _machine_free() -> int:
    """Intention: the machine's free memory in bytes (psutil, else the free page count); 0 when it cannot be read,
    so nothing is kept."""
    try:
        import psutil
        return int(psutil.virtual_memory().available)
    except Exception:  # noqa: BLE001 - try the page count next
        pass
    try:
        import os
        return int(os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except (ValueError, OSError, AttributeError):
        return 0  # Intention: no reading keeps nothing, the safe way


# Intention (BUILD_LOG 2712): how deep bytes_of looks. Real built sides hold their arrays six steps down
# (sides dict -> Side -> its fields -> Levels -> its fields -> list of arrays); a cap of 4 counted them as 0 bytes,
# so the room never filled and every piece was kept (learn_the_dehydrated_form, 2026-12-06 02:45 UTC: MemoryError
# at a 43 GB peak inside SidesOnce.read).
DEPTH = 10


def bytes_of(thing, _seen: set | None = None, _depth: int = 0) -> int:
    """Intention: the bytes of the arrays (and tensors) held in built sides or made rows, each counted once."""
    seen = set() if _seen is None else _seen
    if id(thing) in seen or _depth > DEPTH:
        return 0
    seen.add(id(thing))
    if isinstance(thing, np.ndarray):
        return int(thing.nbytes)
    if hasattr(thing, "element_size") and hasattr(thing, "nelement"):
        # Intention (BUILD_LOG 2623): a torch tensor (a piece's rows) counted by its own size, without importing torch.
        return int(thing.element_size()) * int(thing.nelement())
    if isinstance(thing, dict):
        return sum(bytes_of(v, seen, _depth + 1) for v in thing.values())
    if isinstance(thing, (list, tuple)):
        return sum(bytes_of(v, seen, _depth + 1) for v in thing)
    inside = getattr(thing, "__dict__", None)
    return bytes_of(inside, seen, _depth + 1) if isinstance(inside, dict) else 0  # fault: ok a thing with no fields holds no array, so it keeps no bytes


def first_once(taken, make):
    """Intention (BUILD_LOG 2723): a piece's first read from the innermost open SidesOnce, or made now when none is
    open (as before)."""
    if not _OPEN:
        return make(taken)
    return _OPEN[-1].first(taken, make)


def sides_once(taken, alongside: bool, prefix: str, build) -> dict:
    """Intention: the sides from the innermost open SidesOnce, or built now when none is open."""
    if not _OPEN:
        return build(taken, alongside, prefix)
    return _OPEN[-1].read(taken, alongside, prefix, build)
