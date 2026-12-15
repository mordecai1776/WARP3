# WARP3/projects/behemoth_eye/pairs/resting_rows.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/resting_rows.py
#  Used by   : pairs/pop_net.py (a network's held-back examples: held_x, held_t), tests.
#  Uses      : warp2/room/lets_go.py (HOLDINGS - told once a process, when the warp is beside it); numpy, torch;
#              stdlib atexit, json, shutil, tempfile, threading, weakref, collections, pathlib.
#  Description:
#    A NETWORK'S HELD-BACK EXAMPLES THAT CAN REST ON DISK. Every pop network keeps its newest examples to check
#    itself on (up to its limit). Measured in the live runner 2026-11-27 02:22: 326,601 such rows of 512 numbers,
#    638 MB, and about as much again in the objects around them - the largest thing the runner held; all its
#    weights together were 180 MB. They are only kept and read, never changed in place. Here they are held as
#    they were (the same order, the same limit, each row the very same numbers), and a set that has not been
#    touched since the room last looked can rest: its rows are written to one plain file of their own numbers
#    (no zip) with a note of each row's kind and shape, and dropped from memory. Anything that touches the set -
#    a new example, a check, a save - reads them back first, exactly. Only between pieces of work (`calm`), so a
#    network in the middle of a step is never touched from the side.
#  User intention (Andrew, 2026-11-26 20:36): "the ram use should be adaptive ... it should not ever have to paws
#    for ram"; 2026-11-27 03:27: "Get it done". BUILD_LOG 2320.
# ============================================================================
"""Held-back examples kept in order with a limit, able to rest in a file and come back exactly."""
from __future__ import annotations

import atexit
import json
import shutil
import tempfile
import threading
import weakref
from collections import deque
from pathlib import Path

import numpy as np
import torch

_FOLDER = {"path": None}
_SETS: "weakref.WeakSet" = weakref.WeakSet()
_TOLD = {"done": False}
_MADE = [0]


def _folder() -> Path:
    """Intention: this process's own folder for resting rows, on the machine's own disk; gone when it ends."""
    if _FOLDER["path"] is None:
        _FOLDER["path"] = Path(tempfile.mkdtemp(prefix="warp_resting_rows_"))
        atexit.register(shutil.rmtree, _FOLDER["path"], True)
    return _FOLDER["path"]


class RestingRows:
    """Intention: a network's held rows - used as the deque it replaces (append, clear, len, in order, the last
    one), and able to rest in a file while nothing touches it."""

    def __init__(self, maxlen: int) -> None:
        """Intention: empty, with the limit the network gives; known to the room's one telling."""
        self._rows: deque = deque(maxlen=int(maxlen))
        self._where = None
        self._touched = True
        self._idle = False
        self._lock = threading.RLock()
        _SETS.add(self)
        _tell_the_room()

    @property
    def maxlen(self) -> int:
        """Intention: the most rows it holds."""
        return self._rows.maxlen

    def _awake(self) -> deque:
        """Intention: the rows in memory - read back from their file first when they were resting; and touched."""
        with self._lock:
            if self._where is not None:
                file, notes = self._where
                raw = np.fromfile(file, dtype=np.uint8)
                at = 0
                for kind, shape, size in notes:
                    part = raw[at:at + size].copy()
                    self._rows.append(torch.from_numpy(part.view(np.dtype(kind)).reshape(shape)))
                    at += size
                self._where = None
                file.unlink(missing_ok=True)
            self._touched, self._idle = True, False
            return self._rows

    def __getstate__(self) -> dict:
        """Intention: what a copy or a save of the network carries - the rows themselves and the limit (never the
        file they rest in, nor the lock)."""
        return {"rows": list(self._awake()), "maxlen": self.maxlen}

    def __setstate__(self, state: dict) -> None:
        """Intention: a copy made whole: its own rows, awake, known to the room's telling."""
        self.__init__(state["maxlen"])
        self._rows.extend(state["rows"])

    def append(self, row) -> None:
        """Intention: one more row; the oldest goes when the limit is passed."""
        self._awake().append(row)

    def drop(self, at: int) -> None:
        """Intention: one row taken out by its place; the others keep their order (pairs/balanced_hold.py: room
        made for a new row by letting go the oldest row of the commoner answer, not simply the oldest)."""
        del self._awake()[at]

    def clear(self) -> None:
        """Intention: every row let go for good."""
        self._awake().clear()

    def __iter__(self):
        """Intention: the rows, oldest first."""
        return iter(list(self._awake()))

    def __len__(self) -> int:
        """Intention: how many rows are held (resting or not)."""
        with self._lock:
            return len(self._where[1]) if self._where is not None else len(self._rows)

    def __bool__(self) -> bool:
        """Intention: whether any row is held."""
        return len(self) > 0

    def __getitem__(self, at):
        """Intention: one row by its place (the last is -1)."""
        return self._awake()[at]

    def in_memory(self) -> list:
        """Intention (BUILD_LOG 2969): the rows held in memory now, as they are - never read back from their file and
        not touched, so sizing a pair neither wakes its resting rows nor counts them (resting rows hold no memory)."""
        with self._lock:
            return list(self._rows) if self._where is None else []

    def idle_bytes(self) -> int:
        """Intention: the bytes resting would let go - nought while resting already, empty, or touched since the
        last look (and that look is now taken)."""
        with self._lock:
            if self._where is not None or not self._rows:
                return 0
            idle, self._touched = not self._touched, False
            self._idle = idle        # found idle at this look; any touch after it takes that back
            return sum(int(r.element_size() * r.nelement()) for r in self._rows if torch.is_tensor(r)) if idle else 0

    def rest(self) -> int:
        """Intention: every row written to one file of its own numbers and dropped from memory; the bytes let go.
        Rows on a card, or that are not tensors, are left as they are (the set does not rest)."""
        with self._lock:
            if self._where is not None or not self._rows:
                return 0
            if not all(torch.is_tensor(r) and r.device.type == "cpu" and not r.requires_grad for r in self._rows):
                return 0
            _MADE[0] += 1
            file = _folder() / f"rows_{_MADE[0]}.bin"
            notes, freed = [], 0
            with file.open("wb") as out:
                for row in self._rows:
                    values = np.ascontiguousarray(row.numpy())
                    out.write(values.tobytes())
                    notes.append((str(values.dtype), list(values.shape), int(values.nbytes)))
                    freed += int(values.nbytes)
            self._where = (file, notes)
            self._rows.clear()
            return freed


class _AllRows:
    """Intention: the one thing the room is told of - every set of held rows in this process."""

    def would_free(self) -> int:
        """Intention: the bytes every idle set would let go together."""
        return sum(rows.idle_bytes() for rows in list(_SETS))

    def rest(self) -> None:
        """Intention: every set not touched since the last look rests."""
        for rows in list(_SETS):
            if rows._idle:
                rows.rest()


_ALL = _AllRows()


def _tell_the_room() -> None:
    """Intention: told once a process; only between pieces of work (`calm`). With no warp beside it, nothing is told."""
    if _TOLD["done"]:
        return
    _TOLD["done"] = True
    try:
        from warp2.room.lets_go import HOLDINGS
    except ImportError:
        return
    HOLDINGS.hold(_ALL, lambda a: a.would_free(), lambda a: a.rest(), "networks' held-back examples", calm=True)
