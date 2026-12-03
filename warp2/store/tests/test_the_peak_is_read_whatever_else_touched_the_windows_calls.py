# WARP3/warp2/store/tests/
#   test_the_peak_is_read_whatever_else_touched_the_windows_calls.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/
#              test_the_peak_is_read_whatever_else_touched_the_windows_calls.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/store/raw_captures.py (_peak).
#  Description:
#    THIS PROCESS'S PEAK COMMIT IS READ WHATEVER ELSE IN THE PROCESS HAS
#    TOUCHED THE SAME WINDOWS CALLS. `ctypes.windll` is one cache shared by
#    every module, so whoever got there first decides what GetCurrentProcess
#    gives back; the handle it returns is -1, which as an unsigned number does
#    not fit where ctypes then tries to put it. Measured 2026-11-29: the raw
#    capture backlog raised "OverflowError: int too long to convert" in a test
#    run while the same code worked in the runner. Here the shared cache is
#    set wrong on purpose first, and the peak must still be read.
#  User intention (Andrew; project rules): the design itself is the limit -
#    a part must not depend on who else is in the process. BUILD_LOG 2429.
# ============================================================================
"""The peak commit is read even when something else in the process set those Windows calls up differently."""
import os

from warp2.store.raw_captures import _peak


def test_the_peak_is_a_number_of_bytes():
    assert isinstance(_peak(), int) and _peak() > 0


def test_the_peak_is_read_after_the_shared_windows_cache_was_set_wrong():
    # Intention: the defect, made to happen on purpose. On anything but Windows the peak comes from `resource`
    # and there is no shared cache to poison, so the first line is the whole of it there.
    if os.name != "nt":
        assert _peak() > 0
        return
    import ctypes
    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_size_t   # as another module may leave it
    ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = None
    assert _peak() > 0
