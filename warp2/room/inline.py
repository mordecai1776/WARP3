# WARP3/warp2/room/inline.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/inline.py
#  Used by   : warp2/record/supervisor.py (every step run inside the runner).
#  Uses      : psutil; warp2/room/{peaks,mine}.py (the room left); warp2/room/give_back.py (OwnMemory: what is
#              held and can be got back, let go between pieces of work); warp2/models/free_card.py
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
#    THE GAP BETWEEN STEPS (BUILD_LOG 2896, Muse 3607): the runner grew 7.9 ->
#    21.3 GB with no step's grew_mb owning it. Each inline step's line now
#    also says "gap_before": the runner's size at this step's start against
#    the size the last inline step in this process ended at - the verb, both
#    sizes, the signed difference and the seconds between. It is NOT folded
#    into the step's grew_mb (that stays the step's own) and it does not
#    rewrite the earlier line. Its owner is unknown (the pick between steps,
#    any child step's parent-side cost) and the line says so.
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if
#    it doesn't have enough, it needs to adjust. If it has more, it needs to
#    adjust to that." (BUILD_LOG 1482.)
# ============================================================================
"""What a step run inside the runner grew it by, kept; memory given back when the room is short."""
from __future__ import annotations

import time

# Intention: where the last inline step in this process ended - (verb, committed bytes, monotonic time) - so the
# next step can say the gap between them; None until one has ended.
_LAST_END = None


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
        self.gap = _gap_since_last(self.before)

    def ended(self) -> dict:
        """Intention: the growth kept as the step's need; memory given back when the room left is less than it took."""
        after, peak_after = self.read()
        grew = max(0, after - self.before) if self.before and after else 0
        self.peaks.record(self.verb, grew)
        gave, left, said_back = 0, None, None
        if grew:
            from warp2.room.mine import my_room
            room = self.budget.reading(held=False)["new"] if self.budget else my_room()
            if room < grew:
                said_back = self.give_back()
                left = self.own()
                gave = max(0, after - left)
        # Intention (BUILD_LOG 2893; Muse 3597): the runner's committed size before the step, at its end, and after
        # the give-back, on the same line as gave_back_mb - a give-back above nought with most of the growth still
        # held shows a second holder instead of reading as a pass. None where it was not read (no give-back).
        sizes = {"private_before_mb": round(self.before / 2**20) if self.before else None,
                 "private_end_mb": round(after / 2**20) if after else None,
                 "private_after_give_back_mb": round(left / 2**20) if left else None}
        _ended_at(self.verb, left or after)
        return {"grew_mb": round(grew / 2**20), "gave_back_mb": round(gave / 2**20), **sizes,
                **_peak_said(self.peak_before, peak_after), "gap_before": self.gap,
                "give_back_by_kind": _by_kind(said_back)}


def _by_kind(said) -> dict | None:
    """Intention (BUILD_LOG 2912; Muse 3695): the give-back split by kind, on the step's own line - what each
    told holding let go and what each still holds after it, in MB. None when no give-back ran or it said nothing
    (unknown, never nought). Growth that neither list names is held by something never told to HOLDINGS."""
    if not isinstance(said, dict):
        return None
    mb = lambda pairs: {str(what): round(int(n) / 2**20) for what, n in (pairs or [])}
    return {"let_go_mb": mb(said.get("let_go")), "still_held_mb": mb(said.get("still_held"))}


def _gap_since_last(start: int):
    """Intention: the runner's growth between the last inline step's end and this step's start, on its own -
    None when no inline step has ended in this process yet or either size was not read (unknown, never nought)."""
    if _LAST_END is None or not start or not _LAST_END[1]:
        return None
    verb, end, when = _LAST_END
    return {"after": verb.split(":", 1)[-1], "prev_end_mb": round(end / 2**20), "start_mb": round(start / 2**20),
            "mb": round((start - end) / 2**20), "seconds": round(time.monotonic() - when, 1),
            "owner": "unknown - between steps (the pick, any child step's parent side)"}


def _ended_at(verb: str, size: int) -> None:
    """Intention: remember where this step left the runner (after any give-back), for the next step's gap."""
    global _LAST_END
    _LAST_END = (verb, int(size or 0), time.monotonic())


def _peak_said(before, after) -> dict:
    """Intention: the step's peak as far as it can be known - the exact new high when it set one, else that it did not."""
    if before is None or after is None:
        return {"peak_mb": None, "peak_set_here": None}
    return {"peak_mb": round(after / 2**20), "peak_set_here": after > before}


def _give_back() -> dict:
    """Intention: what this process can let go of without losing work - the Eye (saved first), then everything it
    told it holds and can get back, the collector, and the pages it no longer touches. {"let_go", "still_held"}:
    (what, bytes) for each told holding let go, and for each still held after."""
    from warp2.models.free_card import _put_down_the_eye
    _put_down_the_eye(save=True)
    # Intention (BUILD_LOG 2911): seen 2026-12-13 04:03Z: review_research grew the runner 4.4 -> 23.2 GB and this
    # give-back let go only 1.3 GB (the Eye and the collector); the runner then held ~21.7 GB for hours and every
    # child step (learn_sounds, learn_volumes, learn_depth, train_eye, train_chat) was refused for room. This runs
    # between pieces of work (after a step, or before a child starts), so what may only go when calm goes too -
    # the same give-back a process makes before it would wait (room/give_back.py: HOLDINGS calm, the collector,
    # the pages handed over). What is let go comes back by itself when it is next asked for.
    from warp2.room.give_back import OwnMemory
    said = OwnMemory().give_back()
    # Intention (BUILD_LOG 2912): what stayed, kind by kind, read right after the give-back.
    from warp2.room.lets_go import HOLDINGS
    return {"let_go": said.get("let_go", []), "still_held": HOLDINGS.held_all()}
