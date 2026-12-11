# WARP3/warp2/room/inline.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/inline.py
#  Used by   : warp2/record/supervisor.py (every step run inside the runner).
#  Uses      : psutil; warp2/room/{peaks,mine}.py (the room left); warp2/models/free_card.py
#              (_put_down_the_eye: the Eye saved and let go, only when it is
#              open in this process).
#  Description:
#    WHAT A STEP RUN INSIDE THE RUNNER COST IT. The runner's committed memory
#    (private bytes on Windows; BUILD_LOG 2857) is read before and after the step; the growth is kept as that step's need
#    ("inline:<verb>"), so a step that grows the runner more than a bare child
#    costs is run in a child next time (warp2/record/supervisor.py). When the
#    room left is smaller than what the step just took, the runner gives
#    memory back at once: the garbage collector, and the Eye (saved first)
#    let go if it is open here. What it grew and gave back is said beside
#    the step's outcome.
#    THE PEAK TOO (BUILD_LOG 2879, Muse 3561): before/after hides a spike
#    that rose and fell inside the step. Windows keeps the process's highest
#    commit ever (PeakPagefileUsage, psutil "peak_pagefile"); it only rises.
#    Read before and after: if it rose, the step set the new high and
#    "peak_mb" is that exact high; if not, the step's own peak was at most
#    the old high, and "peak_set_here" says false. Where the system cannot
#    say a peak, both are None - unknown, never a made-up number.
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if
#    it doesn't have enough, it needs to adjust. If it has more, it needs to
#    adjust to that." (BUILD_LOG 1482.)
# ============================================================================
"""What a step run inside the runner grew it by, kept; memory given back when the room is short."""
from __future__ import annotations


def committed(info) -> int:
    """Intention: what a process has committed - its private bytes where the system says them (Windows), else its
    resident size. The working set is not it: Windows trims a runner's working set to tens of MB while it still
    commits gigabytes, so a step measured by working set hid its true growth (BUILD_LOG 2857: the runner went
    4.3 GB -> 20.2 GB private while the steps said they grew 1.8 GB)."""
    private = getattr(info, "private", None)
    return int(private if private else info.rss)


def _own() -> int:
    """Intention: this process's committed memory now (`committed`); nought when it cannot be read."""
    try:
        import psutil
        return committed(psutil.Process().memory_info())
    except Exception:  # fault: ok - an unread size measures nothing, and nothing is decided by it
        return 0


def _peak_of(info):
    """Intention: a process's highest commit so far in bytes, from the same reading as its size (Windows
    peak_pagefile), or None where the system does not say it."""
    peak = getattr(info, "peak_pagefile", None)
    return int(peak) if peak else None


def _own_and_peak() -> tuple:
    """Intention: this process's committed memory and its highest commit so far, from ONE reading; (0, None) when it
    cannot be read."""
    try:
        import psutil
        info = psutil.Process().memory_info()
        return committed(info), _peak_of(info)
    except Exception:  # fault: ok - an unread size measures nothing, and an unread peak stays unknown (None)
        return 0, None


class InlineGrowth:
    """One inline step's growth of the runner, measured from its start to its end."""

    def __init__(self, peaks, verb: str, budget=None, give_back=None, own=None, peak=None) -> None:
        """Intention: the size and the highest commit before the step; where its growth is kept; how the room is
        read, memory given back, and this process's size and highest commit read."""
        self.peaks = peaks
        self.verb = "inline:" + str(verb)
        self.budget = budget
        self.give_back = give_back or _give_back
        # Intention: by default size and peak come from one reading, so measuring
        # the peak adds no second call; a size reader given alone keeps the peak unknown.
        self.own = own or _own
        if own is None and peak is None:
            self.read = _own_and_peak
        else:
            self.read = lambda: (self.own(), peak() if peak else None)
        self.before, self.peak_before = self.read()

    def ended(self) -> dict:
        """Intention: the growth kept as the step's need; memory given back when the room left is less than it took."""
        after, peak_after = self.read()
        grew = max(0, after - self.before) if self.before and after else 0
        self.peaks.record(self.verb, grew)
        gave = 0
        if grew:
            from warp2.room.mine import my_room
            room = self.budget.reading(held=False)["new"] if self.budget else my_room()
            if room < grew:
                self.give_back()
                gave = max(0, after - self.own())
        return {"grew_mb": round(grew / 2**20), "gave_back_mb": round(gave / 2**20), **_peak_said(self.peak_before, peak_after)}


def _peak_said(before, after) -> dict:
    """Intention: the step's peak as far as it can be known - the exact new high when it set one, else that it did not."""
    if before is None or after is None:
        return {"peak_mb": None, "peak_set_here": None}
    return {"peak_mb": round(after / 2**20), "peak_set_here": after > before}


def _give_back() -> None:
    """Intention: what this process can let go of without losing work - the Eye (saved first), then the collector."""
    from warp2.models.free_card import _put_down_the_eye
    _put_down_the_eye(save=True)
    import gc
    gc.collect()
