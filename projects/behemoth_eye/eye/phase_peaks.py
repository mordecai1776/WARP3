# WARP3/projects/behemoth_eye/eye/phase_peaks.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/phase_peaks.py
#  Used by   : warp2/work/side/media_lessons.py (MediaLessons.body - ClipMemory on each "looked" line, 2916; - learn_sounds, learn_pictures, the other
#              media lessons put "peak_by_phase" on their receipt),
#              eye/tests/test_a_turn_says_in_which_phase_its_memory_peaked.py.
#  Uses      : psutil (the process's highest commit so far, Windows "peak_pagefile"), when it is there.
#  Description:
#    IN WHICH PHASE THE MEMORY PEAKED (BUILD_LOG 2914, Muse 3704). learn_sounds peaked at 34 GB and learn_pictures
#    at 38.5 GB on a 16 GB machine (journal 26497, 26501), finishing only through the page file. The receipt said
#    where the SECONDS went (getting the Eye ready, looking, held clips, growing, saving) but not where the MEMORY
#    went, so nobody could say which piece is the lump: the Eye held whole, one clip's look, or the save. Windows
#    keeps the process's highest commit ever; it only rises. Read at every phase change, the rise inside each phase
#    is exactly how much that phase raised the high. Where the system cannot say a peak, the values are None -
#    unknown, never a made-up number.
#    A CLIMB UNDER AN OLD HIGH (BUILD_LOG 2915, Muse 3707 / Codex 910): the high names only the phase that set a
#    NEW record; a phase that climbed a lot under an earlier high showed 0. So the process's CURRENT commit (Windows
#    "pagefile") is read too, at each phase's start and end: "now_mb" {phase: [start, end]} and "climbed_mb"
#    {phase: end - start}. A climb that falls back after the phase was a working copy; one that stays is held.
#    ONE LINE PER CLIP (BUILD_LOG 2916, Muse 3710): a phase line cannot tell one clip's big working copy from a pile
#    many clips add to, or from one join that grows. ClipMemory reads the current commit and the high at each clip's
#    start and end, with the clip's own size: up-and-down per clip, a stair, or one jump on one clip names itself.
#  User intention (Andrew): "should not ever have to pause for ram" - the lump has to be found to be cut.
# ============================================================================
from __future__ import annotations


def own_peak_mb():
    """Intention: this process's highest commit so far in MB (Windows peak_pagefile), or None where unknown."""
    try:
        import psutil
        peak = getattr(psutil.Process().memory_info(), "peak_pagefile", None)
        return round(int(peak) / 2 ** 20) if peak else None
    except Exception:  # noqa: BLE001  # fault: ok - no reading is "unknown", said as None, never a number
        return None


def own_now_mb():
    """Intention (BUILD_LOG 2915): this process's commit right now in MB (Windows pagefile), or None where unknown."""
    try:
        import psutil
        now = getattr(psutil.Process().memory_info(), "pagefile", None)
        return round(int(now) / 2 ** 20) if now else None
    except Exception:  # noqa: BLE001  # fault: ok - no reading is "unknown", said as None, never a number
        return None


class PhasePeaks:
    """Intention: how much each phase of a turn raised the process's memory high, and the phase that raised it most."""

    def __init__(self, first: str, read=own_peak_mb, read_now=own_now_mb) -> None:
        """Intention: start in `first`, with the high as it stands now (what the process held before the turn)."""
        self.read = read
        self.read_now = read_now
        self.now = first
        self.at_start = read()
        self._last = self.at_start
        self.rose: dict[str, int] = {}
        self.spans: dict[str, list] = {}
        self._began = read_now()

    def into(self, phase: str) -> None:
        """Intention: the high's rise since the last change goes to the phase that was running; `phase` runs now."""
        peak = self.read()
        if peak is not None and self._last is not None:
            self.rose[self.now] = self.rose.get(self.now, 0) + max(0, int(peak) - int(self._last))
        if peak is not None:
            self._last = peak
        current = self.read_now()
        # Intention (BUILD_LOG 2915): the phase's own climb, kept even when it set no new high.
        if current is not None and self._began is not None:
            span = self.spans.setdefault(self.now, [int(self._began), int(current)])
            span[1] = int(current)
        self._began = current
        self.now = phase

    def said(self) -> dict:
        """Intention: each phase's rise in MB, the high at start and now, the phase that raised it most, and each
        phase's own climb in current commit (BUILD_LOG 2915) with the phase that climbed most."""
        most = max(self.rose, key=self.rose.get) if any(self.rose.values()) else None
        climbed = {name: end - start for name, (start, end) in self.spans.items()}
        most_climbed = max(climbed, key=climbed.get) if any(v > 0 for v in climbed.values()) else None
        return {"rose_mb": dict(self.rose), "at_start_mb": self.at_start, "peak_mb": self._last,
                "most_in": most, "now_mb": {k: list(v) for k, v in self.spans.items()},
                "climbed_mb": climbed, "most_climbed_in": most_climbed}


def size_mb(data, depth: int = 0):
    """Intention (BUILD_LOG 2916): how big what was read for a clip is, in MB - an array's bytes, bytes' length, or
    the sum over a list/tuple/dict of them; None where nothing in it has a size (unknown, never made up)."""
    if depth > 4 or data is None:
        return None
    nbytes = getattr(data, "nbytes", None)
    if nbytes is None and isinstance(data, (bytes, bytearray)):
        nbytes = len(data)
    if nbytes is not None:
        return round(int(nbytes) / 2 ** 20, 2)
    parts = data.values() if isinstance(data, dict) else data if isinstance(data, (list, tuple)) else ()
    sizes = [x for x in (size_mb(part, depth + 1) for part in parts) if x is not None]
    return round(sum(sizes), 2) if sizes else None


class ClipMemory:
    """Intention (BUILD_LOG 2916, Muse 3710): one clip's memory line - commit at its start and end, how much the high
    rose inside it, and its size - so the shape of a climb (per clip, a stair, one jump) is seen before any cut."""

    def __init__(self, read=own_peak_mb, read_now=own_now_mb) -> None:
        """Intention: the readers; nothing is read until a clip starts."""
        self.read, self.read_now = read, read_now
        self._now, self._peak = None, None

    def start(self) -> None:
        """Intention: a clip begins - its commit and the high as they stand."""
        self._now, self._peak = self.read_now(), self.read()

    def end(self, data=None) -> dict:
        """Intention: the clip's line; a value that cannot be read is None."""
        now, peak = self.read_now(), self.read()
        kept = (int(now) - int(self._now)) if now is not None and self._now is not None else None
        rose = max(0, int(peak) - int(self._peak)) if peak is not None and self._peak is not None else None
        return {"mb_start": self._now, "mb_end": now, "kept_mb": kept, "high_rose_mb": rose, "size_mb": size_mb(data)}
