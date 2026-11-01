# WARP2/projects/behemoth_eye/eye/save_pace.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/save_pace.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye.save).
#  Uses      : stdlib hashlib, os, time.
#  Description:
#    How often the Eye writes itself, and which of its files need writing.
#    SavePace lets a save happen only when the time since the last one is
#    large next to what saving itself costs, so saving stays a small share of
#    the work. The pace is measured, not set: a fast save is always due, a
#    slow one waits longer. ChangedFiles writes a file only when its bytes are
#    not the ones it already wrote there.
#  User intention (Andrew, 2026-07-09): the work lives in OneDrive — "Do not
#    move the fucking loom" — so work with it by writing less. 2026-10-16:
#    "lets do that now and get everything to a working state." Measured that
#    day: every Eye save wrote about 1.2 GB (eye.pt 426 MB, pending.pt 326 MB,
#    maps.json 114 MB, concept_web.json 77 MB ...), about 40 s, every 3 min.
# ============================================================================
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path


# Intention: the share of the Eye's time that saving may take, read from the
# environment like every WARP2 setting; the gap between saves follows from
# it and from what a save is measured to cost.
def save_share() -> float:
    """Intention: WARP2_EYE_SAVE_SHARE, else one tenth; kept between a hundredth and the whole."""
    try:
        share = float(os.environ.get("WARP2_EYE_SAVE_SHARE", "") or 0.1)
    except ValueError:
        share = 0.1
    return min(1.0, max(0.01, share))


class SavePace:
    """When the next save is worth its cost.

    Intention: no fixed interval. The gap after a save is the save's own
    measured cost times (1 - share) / share, smoothed over saves, so saving
    takes about `share` of the time whatever the machine and the Eye's size.
    """

    def __init__(self, clock=time.monotonic) -> None:
        """Intention: nothing saved yet, so the first save is always due."""
        self.clock = clock
        self.last_end = None
        self.cost = 0.0

    def gap(self) -> float:
        """Intention: how long to wait after a save, from what saving costs."""
        share = save_share()
        return self.cost * (1.0 - share) / share

    def due(self) -> bool:
        """Intention: true for the first save, and once the gap since the last one has passed."""
        if self.last_end is None:
            return True
        return self.clock() - self.last_end >= self.gap()

    def began(self) -> float:
        """Intention: the moment a save starts, so its cost can be measured."""
        return self.clock()

    def ended(self, started: float) -> None:
        """Intention: learn what this save cost (smoothed, newest weighed most) and when it ended."""
        now = self.clock()
        spent = max(0.0, now - started)
        self.cost = spent if self.last_end is None else 0.5 * self.cost + 0.5 * spent
        self.last_end = now


class ChangedFiles:
    """Writes a file only when its bytes differ from what was last written there.

    Intention: a 114 MB map rewritten whole when nothing in it moved is pure
    cost on a synced folder. The digest of each file's last bytes is kept;
    the first time, the file on disk is compared, by size first so an
    unequal file is never read.
    """

    def __init__(self) -> None:
        """Intention: no digests yet."""
        self.digests: dict = {}

    @staticmethod
    def _digest(data: bytes) -> str:
        """Intention: one short fingerprint of the bytes."""
        return hashlib.sha256(data).hexdigest()

    def _same_on_disk(self, path: Path, digest: str, size: int) -> bool:
        """Intention: whether the file already there holds these bytes."""
        try:
            if not path.is_file() or path.stat().st_size != size:
                return False
            return self._digest(path.read_bytes()) == digest
        except OSError:
            return False

    def write(self, path: Path, data: bytes, atomic) -> bool:
        """Write `data` to `path` through `atomic(path, write)` unless it is already there; true when written."""
        path = Path(path)
        digest = self._digest(data)
        key = str(path)
        known = self.digests.get(key)
        if known == digest or (known is None and self._same_on_disk(path, digest, len(data))):
            self.digests[key] = digest
            return False
        atomic(path, lambda p: p.write_bytes(data))
        self.digests[key] = digest
        return True
