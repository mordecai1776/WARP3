# WARP2/warp2/room/tests/test_a_windows_child_is_measured_and_never_refused.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/room/tests/test_a_windows_child_is_measured_and_never_refused.py
#  Used by   : pytest (on Windows; skipped elsewhere).
#  Uses      : warp2/room/fence.py (WindowsJob).
#  Description:
#    On Windows a child in a fence is measured and never refused: asking for
#    more than the room it was given is granted (no MemoryError, no crash, no
#    error box), and the job says the most the child used - its true need,
#    above the room. A job that was limited is set free when its room is set
#    again.
#  User intention (Andrew, 2026-11-05): "There should never be a hard cap
#    anywhere ever - it goes against the design principles." 2026-11-09 17:45:
#    "adaptive to what it has access to." (BUILD_LOG 1481; no limit since
#    BUILD_LOG 1491.)
# ============================================================================
from __future__ import annotations

import os
import subprocess
import sys

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="job objects are Windows only")

ASKS = ("import sys, time\n"
        "line = sys.stdin.readline()\n"
        "try:\n"
        "    held = bytearray(int(line) * 2**20)\n"
        "    print('held', flush=True)\n"
        "except MemoryError:\n"
        "    print('refused', flush=True)\n")


def _child(asks_mb: int, room_mb: int):
    """Intention: a child fenced to `room_mb`, then asked to hold `asks_mb`; what it said and its peak."""
    from warp2.room.fence import WindowsJob
    proc = subprocess.Popen([sys.executable, "-c", ASKS], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    job = WindowsJob(proc.pid, room_mb * 2 ** 20)
    said, _ = proc.communicate(f"{asks_mb}\n", timeout=120)
    peak = job.peak()
    job.close()
    return said.strip(), peak


def test_a_child_asking_past_its_room_is_given_it_and_its_true_need_is_known():
    """Intention: 400 MB asked in a 200 MB room is held, not refused; the peak says about 400 MB - the need, not
    the room."""
    said, peak = _child(400, 200)
    assert said == "held"
    assert peak >= 400 * 2 ** 20
    said, small = _child(50, 200)
    assert said == "held" and 50 * 2 ** 20 <= small < peak
    print(f"\n  [OK] 400 MB asked in a 200 MB room was held; peak {peak / 2 ** 20:.0f} MB is its true need")


def test_a_job_limited_before_is_set_free():
    """Intention: a job given a Windows memory limit by hand is free again once its room is set through the fence."""
    import ctypes
    from warp2.room import fence as fence_file
    proc = subprocess.Popen([sys.executable, "-c", ASKS], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    job = fence_file.WindowsJob(proc.pid, 200 * 2 ** 20)
    info = fence_file._extended()()
    info.BasicLimitInformation.LimitFlags = 0x00000200
    info.JobMemoryLimit = 200 * 2 ** 20
    assert job.k.SetInformationJobObject(ctypes.c_void_p(job.job), fence_file._EXTENDED_INFO, ctypes.byref(info),
                                         ctypes.sizeof(info))
    job.cap(200 * 2 ** 20)
    said, _ = proc.communicate("400\n", timeout=120)
    job.close()
    assert said.strip() == "held" and fence_file.WindowsJob.capped is False
