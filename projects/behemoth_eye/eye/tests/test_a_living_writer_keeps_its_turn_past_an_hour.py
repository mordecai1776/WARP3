# WARP3/projects/behemoth_eye/eye/tests/test_a_living_writer_keeps_its_turn_past_an_hour.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_living_writer_keeps_its_turn_past_an_hour.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/merge_lock.py (MergeLock, HoldMark), eye/owner_alive.py
#              (OwnerAlive); os, subprocess, sys, threading, time.
#  Description:
#    A living writer keeps its file's turn however long it holds it: age is
#    no proof that its pid was reused; the process's birth time is. An old
#    mark with no birth time is cleared only if the process now using its
#    pid was born after the mark was written. And clearing a gone hold never
#    moves a living writer's hold aside, not even for a moment.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    codex-468/469 and muse-1781/1782 (BUILD_LOG 1647/1648): the 1644 lock
#    still cleared a living writer's hold after an hour, and clearing moved
#    the hold aside before checking it.
# ============================================================================
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time

from projects.behemoth_eye.eye.merge_lock import HoldMark, MergeLock
from projects.behemoth_eye.eye.owner_alive import OwnerAlive


def _sleeper():
    """Intention: a living process standing in for a writer in another process."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    time.sleep(0.3)
    return child


def _try_to_take(target, got: list, **kwargs):
    """Intention: a contender in its own thread, so a test can see it is still waiting."""
    def run():
        with MergeLock(target, pause_seconds=0.02, **kwargs) as lock:
            got.append(lock.held)
    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    return worker


def test_a_living_writers_hold_is_kept_past_an_hour(tmp_path):
    """Intention: the writer lives and its mark carries its true birth; two hours of age do not clear it."""
    target = tmp_path / "prerequisites.json"
    lock = tmp_path / "prerequisites.json.lock"
    writer = _sleeper()
    try:
        born = OwnerAlive().born(writer.pid)
        lock.write_text(HoldMark(writer.pid, 1, "slow-writer", written=time.time() - 7200, born=born).text(),
                        encoding="ascii")
        old = time.time() - 7200
        os.utime(lock, (old, old))
        got = []
        worker = _try_to_take(target, got, reused_pid_seconds=1.0)
        time.sleep(0.8)
        assert got == []
        assert HoldMark.read(lock.read_text(encoding="ascii")).name == "slow-writer"
    finally:
        writer.kill()
        writer.wait(timeout=30)
    worker.join(timeout=10)
    assert got == [True]


def test_an_old_mark_without_birth_is_kept_while_its_writer_may_live(tmp_path):
    """Intention: a mark from before birth times (BUILD_LOG 1644 form) whose pid's process is older than the mark
    may be its writer; it waits, it is not cleared for its age."""
    target = tmp_path / "kept_rows.pt"
    lock = tmp_path / "kept_rows.pt.lock"
    writer = _sleeper()
    try:
        lock.write_text(f"{writer.pid} 1 old-form {time.time():.3f}", encoding="ascii")
        old = time.time() - 7200
        os.utime(lock, (old, old))
        got = []
        worker = _try_to_take(target, got, reused_pid_seconds=1.0)
        time.sleep(0.8)
        assert got == []
    finally:
        writer.kill()
        writer.wait(timeout=30)
    worker.join(timeout=10)
    assert got == [True]


def test_an_old_mark_whose_pid_was_born_after_it_is_cleared(tmp_path):
    """Intention: a process born after a mark was written cannot have written it; that pid was reused."""
    target = tmp_path / "kept_rows.pt"
    lock = tmp_path / "kept_rows.pt.lock"
    writer = _sleeper()
    try:
        if OwnerAlive().born(writer.pid) is None:
            return  # this system cannot say when a process was born; nothing to check here
        lock.write_text(f"{writer.pid} 1 old-form {time.time() - 600:.3f}", encoding="ascii")
        got = []
        worker = _try_to_take(target, got)
        worker.join(timeout=5)
        assert got == [True]
    finally:
        writer.kill()
        writer.wait(timeout=30)


def test_clearing_never_moves_a_living_writers_hold_aside(tmp_path, monkeypatch):
    """Intention: a clearer that read a gone hold, while a living writer has since made a new one, leaves the new
    hold where it is - no move aside and back, during which a third writer could take the turn."""
    target = tmp_path / "prerequisites.json"
    lock_path = tmp_path / "prerequisites.json.lock"
    gone_text = "1 1 gone-writer 0"
    living = HoldMark(os.getpid(), threading.get_ident(), "living-successor")
    lock_path.write_text(living.text(), encoding="ascii")
    moved = []
    real_rename = os.rename

    def watched_rename(src, dst, *args, **kwargs):
        if os.fspath(src) == os.fspath(lock_path):
            moved.append(os.fspath(dst))
        return real_rename(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "rename", watched_rename)
    clearer = MergeLock(target)
    clearer.mark = HoldMark.mine()
    clearer._clear(gone_text)
    assert moved == []
    assert HoldMark.read(lock_path.read_text(encoding="ascii")).name == "living-successor"


def test_a_clearing_turn_left_by_a_gone_clearer_does_not_block(tmp_path):
    """Intention: a clearer that ended mid-clear leaves its clearing turn; the next clearer removes it and goes on."""
    ended = subprocess.Popen([sys.executable, "-c", "pass"])
    ended.wait(timeout=30)
    target = tmp_path / "prerequisites.json"
    (tmp_path / "prerequisites.json.lock").write_text(f"{ended.pid} 1 crashed 0", encoding="ascii")
    (tmp_path / "prerequisites.json.lock.clearing").write_text(f"{ended.pid} 1 crashed-clearer 0", encoding="ascii")
    started = time.monotonic()
    with MergeLock(target) as lock:
        assert lock.held
    assert time.monotonic() - started < 5
    assert not (tmp_path / "prerequisites.json.lock.clearing").exists()
