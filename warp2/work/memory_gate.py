# WARP2/warp2/work/memory_gate.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/memory_gate.py
#  Used by   : warp2/work/loop.py (waits between work passes),
#              warp2/work/memory_floor.py (the same floor, checked inside the picture work,
#              against free RAM and free commit — free_commit_bytes).
#  Uses      : warp2/settings.py; stdlib ctypes, os, time.
#  Description:
#    Keep the runner from starting another pass when Windows is already low
#    on physical RAM or commit headroom. Waiting happens between passes, so the current step
#    can finish and its receipt can be written. ALL_STOP and clean reloads
#    remain responsive while it waits.
#    Each "Low free" and "recovered" line carries the local time it was written
#    (BUILD_LOG 865).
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


def wait_for_headroom(stop, boundary=None) -> str:
    """Wait between passes for both known memory reserves; return why it ended."""
    if MIN_FREE_MB <= 0:
        return ""
    floor = MIN_FREE_MB * 2**20
    free, kind = _headroom()
    if free is None or free >= floor:
        return ""

    print(f"[WARP2] {_now()} Low free {kind} ({free / 2**20:.0f} MB); waiting for "
          f"{MIN_FREE_MB} MB before starting more work.", flush=True)
    next_boundary = time.monotonic()
    while free is not None and free < floor:
        if stop.raised():
            return "ALL_STOP is raised"
        if boundary is not None and time.monotonic() >= next_boundary:
            ending = boundary()
            if ending:
                return str(ending)
            next_boundary = time.monotonic() + BOUNDARY_SECONDS
        time.sleep(CHECK_SECONDS)
        free, kind = _headroom()
    if free is not None:
        label = "RAM" if kind == "RAM" else kind.capitalize()
        print(f"[WARP2] {_now()} {label} recovered ({free / 2**20:.0f} MB free); resuming.", flush=True)
    return ""
