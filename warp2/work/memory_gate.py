# WARP2/warp2/work/memory_gate.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/memory_gate.py
#  Used by   : warp2/work/loop.py (waits between work passes),
#              warp2/work/memory_floor.py (the same floor, checked inside the picture work,
#              against free RAM and free commit — free_commit_bytes).
#  Uses      : warp2/settings.py; warp2/room/give_back.py (OwnMemory);
#              stdlib ctypes, os, time.
#  Description:
#    Keep the runner from starting another pass when Windows is already low
#    on physical RAM or commit headroom. Waiting happens between passes, so the current step
#    can finish and its receipt can be written. ALL_STOP and clean reloads
#    remain responsive while it waits.
#    Each "Low free" and "recovered" line carries the local time it was written
#    (BUILD_LOG 865).
#    Before it waits, and at each look while it waits, the process gives back
#    its own memory (warp2/room/give_back.py): it waits only for what giving
#    back did not cover (BUILD_LOG 1493; Andrew, 2026-11-10 04:14: "it should
#    be adaptive").
#    The "recovered" line closes the wait with one row: what it gave back in
#    all, what it took back while it waited (its own RAM rising again between
#    givings back), and how long it waited (BUILD_LOG 1496; Muse-1567/1569:
#    the churn number, on the same row as the give-back).
#  User intention: protect ongoing work from a low-memory start while keeping
#    stop and reload controls responsive.
# ============================================================================
"""A small memory reserve for the continuously running work loop."""
from __future__ import annotations

import os
import time

from warp2.settings import number

MIN_FREE_MB = number("WARP2_MIN_FREE_MEMORY_MB", 1536, minimum=0)
CHECK_SECONDS = 2.0
BOUNDARY_SECONDS = 15.0


def free_physical_bytes() -> int | None:
    """Available physical RAM, or None when this platform cannot report it."""
    if os.name == "nt":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            """Intention: the Windows MEMORYSTATUSEX layout, so GlobalMemoryStatusEx can fill in free RAM."""
            _fields_ = [
                ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(status.ullAvailPhys)
        return None
    if hasattr(os, "sysconf"):
        try:
            return int(os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
        except (OSError, ValueError):
            pass
    return None


def free_commit_bytes() -> int | None:
    """Memory Windows can still promise programs (RAM plus page file), or None where it cannot say.

    Intention (2026-10-17, BUILD_LOG 302): Windows refuses memory once its
    commit is used up, even with RAM free, and native code that does not check
    the refusal crashes with an access violation. Measured that night: 328 MB
    of 39.7 GB commit left while 3.5 GB of RAM was free. Both the picture floor
    and the between-pass gate read this reserve.
    """
    if os.name != "nt":
        return None
    import ctypes

    class MemoryStatus(ctypes.Structure):
        """Intention: the Windows MEMORYSTATUSEX layout, so GlobalMemoryStatusEx can fill in free commit."""
        _fields_ = [
            ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(status)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return int(status.ullAvailPageFile)
    return None


def floor_bytes() -> int:
    """The free memory the warp keeps for the rest of the machine, in bytes.

    Intention (Andrew, 2026-11-08 15:39: "it needs to at least leave enough for a simple game like Oxygen Not
    Included to run in the background"; warp2/work/background_room.py): the floor is measured - the largest program
    outside the warp seen on this machine - not set. The setting stands only while nothing has been measured yet
    (the room cannot be read), and a setting of nought still turns the floor off.
    """
    if MIN_FREE_MB <= 0:
        return 0
    try:
        from warp2.work.background_room import background_room
        measured = int(background_room().needed())
        has_measured = background_room().measured()
    except Exception:  # fault: ok - a machine whose processes cannot be read keeps the set floor
        measured, has_measured = 0, False
    return measured if (measured > 0 or has_measured) else int(MIN_FREE_MB) * 2**20


def _headroom() -> tuple:
    """Intention: the tighter known reserve, with its name; unknown readings are not zero."""
    known = [(free, name) for free, name in
             ((free_physical_bytes(), "RAM"), (free_commit_bytes(), "commit headroom"))
             if free is not None]
    return min(known, key=lambda item: item[0]) if known else (None, "memory")


def _now() -> str:
    """Intention (2026-10-28, BUILD_LOG 865): the local time each memory line was written,
    so a dip in web.log can be placed against the journal and the restarts."""
    return time.strftime("%Y-%m-%d %H:%M:%S")


class WaitTally:
    """One wait's row: given back in all, taken back while waiting, and how long.

    Intention (BUILD_LOG 1496; Muse-1567, agreed Claude-458): a giving back that the process takes straight back
    is churn, not room. Taken back is what the process held again at a giving back above what it held right after
    the one before, so a wait that gives and re-grows the same memory shows it on the same row as the give-back.
    """

    def __init__(self) -> None:
        """Intention: nothing given, nothing taken back, the clock started."""
        self.gave = self.took_back = 0
        self.last_after = None
        self.started = time.monotonic()

    def add(self, gave: dict) -> None:
        """Intention: one giving back counted, and any rise since the last one counted as taken back."""
        self.gave += int(gave.get("freed", 0))
        before, after = gave.get("before"), gave.get("after")
        if self.last_after is not None and before is not None:
            self.took_back += max(0, int(before) - self.last_after)
        if after is not None:
            self.last_after = int(after)

    def row(self) -> str:
        """Intention: the row's words, in MB and seconds, the way the other memory lines say them."""
        return (f"gave back {self.gave / 2**20:.0f} MB in all, took back {self.took_back / 2**20:.0f} MB while "
                f"waiting, waited {time.monotonic() - self.started:.0f} s")


def wait_for_headroom(stop, boundary=None, own=None) -> str:
    """Wait between passes for both known memory reserves; return why it ended.

    Intention (Andrew, 2026-11-10 04:14: "it should be adaptive"; BUILD_LOG 1493): GIVE BACK FIRST, WAIT ONLY FOR THE
    REST. A process that is short of room gives its own unused memory back before it waits for anyone else's, and
    again at each look while it waits - a waiting process is touching nothing, so all it holds in RAM is free to go.
    """
    floor = floor_bytes()
    if floor <= 0:
        return ""
    free, kind = _headroom()
    if free is None or free >= floor:
        return ""
    if own is None:
        from warp2.room.give_back import OwnMemory
        own = OwnMemory()
    tally = WaitTally()
    gave = own.give_back()
    tally.add(gave)
    was, short = free, kind
    free, kind = _headroom()
    covered = free is None or free >= floor
    then = "which made the room" if covered else "still short, so waiting"
    print(f"[WARP2] {_now()} Low free {short} ({was / 2**20:.0f} MB) against {floor / 2**20:.0f} MB (room for the "
          f"rest of the machine); gave back {gave['freed'] / 2**20:.0f} MB of its own, {then} before starting more "
          f"work.", flush=True)
    next_boundary = time.monotonic()
    while free is not None and free < floor:
        if stop.raised():
            return "ALL_STOP is raised"
        if boundary is not None and time.monotonic() >= next_boundary:
            ending = boundary()
            if ending:
                return str(ending)
            tally.add(own.give_back())
            next_boundary = time.monotonic() + BOUNDARY_SECONDS
        time.sleep(CHECK_SECONDS)
        free, kind = _headroom()
    if free is not None:
        label = "RAM" if kind == "RAM" else kind.capitalize()
        print(f"[WARP2] {_now()} {label} recovered ({free / 2**20:.0f} MB free); {tally.row()}; resuming.",
              flush=True)
    return ""
