# WARP3/warp2/control/tests/test_a_command_box_is_not_the_window.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_command_box_is_not_the_window.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/windows.py (is_a_console, CONSOLE_CLASSES).
#  Description:
#    The window keeper counts a window process as open only when it shows a window that is not a command box: the
#    box OPEN_WINDOW.bat runs in (py.exe's console, whose command also names warp2.app) is not the warp's window.
#  User intention (Andrew, 2026-11-02 01:01): "I always want the window open on a nexus." (2026-12-05 13:18):
#    "were is the dam GUI". BUILD_LOG 2695.
# ============================================================================
"""A command box is not the window."""
from __future__ import annotations

from warp2.control.windows import CONSOLE_CLASSES, is_a_console


def test_the_boxes_a_window_is_started_from_are_not_the_window():
    """Intention: the old console, the Windows Terminal host and the pseudo-console are boxes."""
    for name in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow"):
        assert is_a_console(name)
    assert set(CONSOLE_CLASSES) == {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow"}


def test_the_warps_own_window_is_a_window():
    """Intention: the Qt window the warp shows (as read on the PC 2026-12-05) and an unknown class are windows."""
    assert not is_a_console("Qt6112QWindowIcon")
    assert not is_a_console("")
