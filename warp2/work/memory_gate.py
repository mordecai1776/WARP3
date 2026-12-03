# WARP3/warp2/work/memory_gate.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/memory_gate.py
#  Used by   : warp2/work/loop.py (waits between work passes),
#              warp2/work/memory_floor.py (the same floor, checked inside the picture work,
#              against free RAM and free commit — free_commit_bytes).
#  Uses      : warp2/settings.py; warp2/room/give_back.py (OwnMemory);
#              stdlib ctypes, os, time.
#  Description:
#    THE MACHINE'S OWN MEMORY READINGS, AND WHAT THE RUNNER DOES WHEN THE ROOM
#    IS SHORT: IT NARROWS THE WORK, IT DOES NOT WAIT (BUILD_LOG 2439). Between
#    passes the process gives back its own unused memory; if what is short is
#    its own grown memory it asks for a fresh start; and then THE PASS GOES ON.
#    When the room is short the pass takes a step that sizes its own work to
#    the room (warp2/room/tight.py, warp2/work/side/turns.py), so the warp is
#    always doing something and never sleeps on another program's memory.
#    Before this it slept between passes until the rest of the machine gave
#    memory back, and the window said "Paused for memory" while it did - which
#    Andrew asked for to be gone twice (2026-11-26 20:36, 2026-11-29 19:00).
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

MIN_FREE_MB = number("WARP3_MIN_FREE_MEMORY_MB", 1536, minimum=0)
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
        """Intention: the row's words, in MB and seconds, the way the other memory lines say them. They no longer
        say "while waiting" (BUILD_LOG 2439), because nothing waits: it is what one making of room came to."""
        return (f"gave back {self.gave / 2**20:.0f} MB in all, took back {self.took_back / 2**20:.0f} MB of it, "
                f"in {time.monotonic() - self.started:.0f} s")


# Intention (BUILD_LOG 2300): how many times this process has come to the gate, and its own memory the first time.
_SEEN = {"calls": 0, "first_private": None}


def _own_private():
    """Intention: the memory that is this process's alone (what a fresh start of it would give back), in bytes; None
    when it cannot be read."""
    try:
        import psutil
        info = psutil.Process(os.getpid()).memory_info()
        return int(getattr(info, "private", None) or info.vms)
    except Exception:  # fault: ok - a machine that cannot be read is never started fresh for memory; it waits as before
        return None


def own_memory_is_what_is_short(free: int, floor: int, private=None) -> bool:
    """Intention (BUILD_LOG 2300; Andrew 2026-11-26 20:36: "it should not ever have to paws for ram"): is the memory
    the machine is short of this process's own - has it grown, since it first came to the gate, by at least what is
    short? Then waiting can never end (measured 2026-11-26: the runner held 16 GB of its own on a 16 GB machine and
    waited for memory only it could give), and a fresh start of it gives the room back. Never on its first time at
    the gate, so a process that starts short waits as before and cannot start itself over and over."""
    private = _own_private() if private is None else private
    if private is None:
        return False
    if _SEEN["first_private"] is None:
        _SEEN["first_private"] = private
        return False
    return _SEEN["calls"] > 1 and (private - _SEEN["first_private"]) >= (floor - free)


def fit_to_the_room(stop, boundary=None, own=None, start_fresh=None) -> str:
    """Make room between passes, and say what ended the pass loop - "" to go straight on.

    Intention (Andrew, 2026-11-29 19:00: "the memory should not work like that it should adapt to what is there
    with what it is doing"; BUILD_LOG 2439): THIS NEVER WAITS. Short of room, the process first gives back its own
    unused memory (BUILD_LOG 1493), and if what is still short is its own grown memory it asks for a fresh start
    (BUILD_LOG 2300). Then it returns, and the pass goes on with work that fits the room it actually has
    (warp2/room/tight.py says how much that is; warp2/work/side/turns.py chooses by it). `stop` is still read, so
    ALL_STOP ends the pass loop as it always did.
    """
    _SEEN["calls"] += 1
    if _SEEN["first_private"] is None:
        _SEEN["first_private"] = _own_private()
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
    # Intention (BUILD_LOG 2439): the words say what now happens, and nothing in them says the warp stopped.
    # The window reads these lines (warp2/progress/health.py), so the words and what is true are one thing.
    if covered:
        print(f"[WARP3] {_now()} Room was tight ({was / 2**20:.0f} MB free {short} against {floor / 2**20:.0f} MB "
              f"of room for the rest of the machine); gave back {gave['freed'] / 2**20:.0f} MB of its own, which "
              f"made the room; the pass goes on.", flush=True)
    # Intention (BUILD_LOG 2300): still short after giving back, and what is short is this process's own grown
    # memory - it asks for its own fresh start through the reload door (`start_fresh` raises the ask, `boundary`
    # takes it up as any reload), between passes, so no step is cut. Anything going wrong here leaves the old wait.
    if not covered and start_fresh is not None and boundary is not None:
        try:
            if own_memory_is_what_is_short(free, floor):
                start_fresh()
                ending = boundary()
                if ending:
                    print(f"[WARP3] {_now()} What is short is this process's own memory; starting fresh between "
                          f"passes instead of waiting ({ending}).", flush=True)
                    return str(ending)
        except Exception as exc:  # fault: ok - the fresh start is an offer; failing at it, the pass narrows instead
            print(f"[WARP3] {_now()} could not ask for a fresh start ({type(exc).__name__}: {exc}); the pass runs "
                  f"what fits the room instead.", flush=True)
    # Intention: the room is short and it is not this process's to give - so the pass goes on and takes work that
    # sizes itself to what is there. The words say exactly that, and the window reads them (warp2/progress/
    # health.py): nothing says "paused" any more, because nothing pauses.
    if not covered:
        print(f"[WARP3] {_now()} Room is tight ({(free or 0) / 2**20:.0f} MB free against "
              f"{floor / 2**20:.0f} MB of room for the rest of the machine); {tally.row()}; "
              f"the pass runs the work that sizes itself to the room.", flush=True)
    if stop.raised():
        return "ALL_STOP is raised"
    # Intention: a reload asked for while the room was being made is taken up here, between passes, as it was
    # while this waited (BUILD_LOG 865): the pass loop ends on it and the new code starts the next pass.
    if boundary is not None:
        ending = boundary()
        if ending:
            return str(ending)
    return ""


# Intention: the name this was called by before it stopped waiting (BUILD_LOG 2439), kept so nothing that asks for
# it by the old name breaks. It does the new thing: it fits the work to the room and returns.
wait_for_headroom = fit_to_the_room
