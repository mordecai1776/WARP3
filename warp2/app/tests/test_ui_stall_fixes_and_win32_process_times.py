# WARP3/warp2/app/tests/test_ui_stall_fixes_and_win32_process_times.py
#
#  Pathway   : WARP3/warp2/app/tests/test_ui_stall_fixes_and_win32_process_times.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/record/processes.py, the cockpit's KeyValue, tiles and cards.
#  Description: BUILD_LOG 2851 - process start times read through Win32 GetProcessTimes (no powershell.exe), a
#    KeyValue that does not redraw an unchanged value, and the Home Eye card that opens the Eye.
#  User intention: BUILD_LOG 2851 (the cockpit must not stall).
"""Tests for Build 2851: Win32 GetProcessTimes replacing powershell.exe in processes.py, KeyValue.set
short-circuit, fast stylesheet labels in tiles/cards, and clickable Home Eye card."""
from __future__ import annotations

import os
import subprocess

import pytest


# Intention: win32 start ticks matches powershell without spawning subprocess.
def test_win32_start_ticks_matches_powershell_without_spawning_subprocess():
    from warp2.record import processes

    if not processes.WINDOWS:
        pytest.skip("Windows-only Win32 kernel32 check")
    pid = os.getpid()
    done_one = processes._ask_windows_start(pid)
    assert done_one.args == "kernel32" and done_one.returncode == 0
    assert done_one.stdout.strip().isdigit()

    done_many = processes._ask_windows_starts([pid, 999_999_999])
    assert done_many.args == "kernel32" and done_many.returncode == 0
    lines = dict(line.split() for line in done_many.stdout.splitlines() if line.strip())
    assert lines[str(pid)] == done_one.stdout.strip()
    assert lines["999999999"] == "-"

    # Cross-check exact tick agreement against PowerShell StartTime.Ticks.
    ps = subprocess.run(
        ["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {pid}).StartTime.Ticks"],
        capture_output=True, text=True, timeout=10, shell=False,
    )
    assert ps.returncode == 0 and ps.stdout.strip() == done_one.stdout.strip()


# Intention: key value short circuits unchanged and home eye card opens eye.
def test_key_value_short_circuits_unchanged_and_home_eye_card_opens_eye(tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    pytest.importorskip("qfluentwidgets")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from warp2.app.parts.cards import KeyValue
    from warp2.app.parts.tiles import HeldTile, Tile

    kv = KeyValue()
    kv.set([("a", "1"), ("b", "2")])
    calls = []
    orig_write = kv.lines[0].write
    kv.lines[0].write = lambda n, v: (calls.append((n, v)), orig_write(n, v))
    kv.set([("a", "1"), ("b", "2")])
    assert calls == [], "identical pairs must short-circuit without touching labels"
    kv.set([("a", "1"), ("b", "3")])
    assert len(calls) == 1

    # Smoke-test fast-stylesheet tiles construct cleanly.
    t = Tile("k", "Cap", "1m ago", "#10B981", [(1, "#10B981")])
    ht = HeldTile("The Eye", "19 parts")
    assert t.key == "k" and ht.key == "eye_tree"

    from warp2.app.feed import Feed
    from warp2.app.pages.home import HomePage

    page = HomePage(Feed(tmp_path, tmp_path / "state"))
    opened = []
    page.open_page = opened.append
    page.eye_card.clicked.emit()
    assert opened == ["eye_tree"]
    app.processEvents()
