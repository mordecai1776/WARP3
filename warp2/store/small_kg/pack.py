# WARP3/warp2/store/small_kg/pack.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/pack.py
#  Used by   : warp2/store/small_kg/{build,rows,postings,endings,names}.py.
#  Uses      : warp2/equation_book/keep.py, warp2/store/small_kg/cache.py.
#  Description:
#    MANY KEPT PARTS IN ONE FILE. Each part of the small KG (a column of a page
#    of facts, a page of an index) is kept by the function book on its own -
#    keep_values for a column of numbers, keep_bytes for a run of bytes - and
#    the kept parts are written one after another in one pack file. At the end
#    of the file is where each part starts (itself kept by the function book)
#    and, in the last eight bytes, where that list starts. Reading part i reads
#    only its bytes and unfolds only it; what was unfolded stays a while
#    (cache.py) for the next question.
#  User intention (Andrew, 2026-11-15 13:24): "everything's in its smallest
#    form until it's about to be used." (13:23): stored "in the functions by
#    compression by function system that we already made."
# ============================================================================
"""Kept parts back to back in one file, each unfolded alone when asked for."""
from __future__ import annotations

import os
import struct
import threading
from pathlib import Path

import numpy as np

from warp2.equation_book.keep import bytes_back, keep_values, values_back
from warp2.store.small_kg.cache import Unfolded

_TAIL = struct.Struct("<q")
# Intention: one cache of unfolded parts for every pack this process reads.
UNFOLDED = Unfolded()


class PackWriter:
    """Intention: kept parts written one after another, the list of where each starts written last."""

    def __init__(self, path) -> None:
        """Intention: a new pack written beside its final place, moved in only when whole."""
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._temp = self.path.with_name(self.path.name + ".writing")
        self._handle = open(self._temp, "wb")
        self._starts = [0]

    def add_kept(self, kept: bytes) -> int:
        """Intention: one part already kept by the function book, added; its number in the pack."""
        self._handle.write(kept)
        self._starts.append(self._starts[-1] + len(kept))
        return len(self._starts) - 2

    def close(self) -> int:
        """Intention: the list of starts written, the file synced and moved into place; the pack's size."""
        where = self._starts[-1]
        listed = keep_values(np.asarray(self._starts, dtype=np.int64))
        self._handle.write(listed)
        self._handle.write(_TAIL.pack(where))
        self._handle.flush()
        os.fsync(self._handle.fileno())
        self._handle.close()
        os.replace(self._temp, self.path)
        return where + len(listed) + _TAIL.size


def read_trouble(pack, number: int, start: int, length: int, trouble: OSError) -> str:
    """Intention: when reading a part fails, say which file, which part, where it starts and how long
    it is, the parts beside it, and what the file is now (size, Windows file attributes), so the
    failure can be traced to its cause (Grok 1047, Muse 3322/3327: web receipt 129499, OSError 22)."""
    told = [f"{trouble.strerror or trouble}", f"pack {pack.path}", f"part {number} of {pack.parts}",
            f"starts at {start}", f"length {length}"]
    told.append("starts beside it " + str([int(v) for v in pack.starts[max(number - 1, 0):number + 3]]))
    try:
        seen = os.fstat(pack._handle.fileno())
        told.append(f"open file size {seen.st_size}")
    except (OSError, ValueError) as unseen:
        told.append(f"open file size unreadable ({unseen!r})")
    try:
        named = os.stat(pack.path)
        told.append(f"file on disk size {named.st_size}, changed {named.st_mtime:.0f}")
        told.append(f"file attributes {hex(getattr(named, 'st_file_attributes', 0))}")
    except OSError as unseen:
        told.append(f"file on disk unreadable ({unseen!r})")
    return "; ".join(told)


class Pack:
    """Intention: a pack file read part by part; each part unfolded only when asked for."""

    def __init__(self, path) -> None:
        """Intention: the pack at `path`; only the list of starts is read now."""
        self.path = Path(path)
        self._lock = threading.Lock()
        self._handle = open(self.path, "rb")
        self._handle.seek(-_TAIL.size, os.SEEK_END)
        end = self._handle.tell()
        where = _TAIL.unpack(self._handle.read(_TAIL.size))[0]
        self._handle.seek(where)
        self.starts = values_back(self._handle.read(end - where))
        self.parts = len(self.starts) - 1

    def kept(self, number: int) -> bytes:
        """Intention: part `number` as it is kept (not unfolded)."""
        with self._lock:
            start = int(self.starts[number])
            length = int(self.starts[number + 1] - self.starts[number])
            try:
                self._handle.seek(start)
                return self._handle.read(length)
            except OSError as trouble:
                raise OSError(trouble.errno, read_trouble(self, number, start, length, trouble)) from trouble

    def values(self, number: int) -> np.ndarray:
        """Intention: part `number`, a column of whole numbers, unfolded (or as unfolded a moment ago)."""
        def make():
            """Intention: the part unfolded, and what it weighs."""
            column = values_back(self.kept(number))
            return column, column.nbytes + 96
        return UNFOLDED.get((str(self.path), number), make)

    def raw(self, number: int) -> bytes:
        """Intention: part `number`, a run of bytes, unfolded (or as unfolded a moment ago)."""
        def make():
            """Intention: the part unfolded, and what it weighs."""
            found = bytes_back(self.kept(number))
            return found, len(found) + 64
        return UNFOLDED.get((str(self.path), number, "raw"), make)

    def close(self) -> None:
        """Intention: the file let go."""
        self._handle.close()
