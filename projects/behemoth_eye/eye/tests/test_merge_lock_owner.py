# WARP3/projects/behemoth_eye/eye/tests/test_merge_lock_owner.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_merge_lock_owner.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/merge_lock.py (MergeLock, HoldMark), eye/owner_alive.py
#              (OwnerAlive); threading, subprocess, sys.
#  Description:
#    A file's turn is never shared while the writer holding it lives: not
#    after a long wait, not when the hold file is old. A hold is cleared when
#    its writer is gone. A writer lets go only of its own hold, never of a
#    newer writer's. These are codex-467's two live-owner probes, plus the
#    let-go-by-name case it named. Since BUILD_LOG 1648 a reused pid is found
#    by its birth time, not by age.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    codex-467 / BUILD_LOG 1643: the first MergeLock went ahead unheld after a
#    wait, cleared a living writer's hold by age, and let go by name.
# ============================================================================
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time

from projects.behemoth_eye.eye.merge_lock import HoldMark, MergeLock
from projects.behemoth_eye.eye.owner_alive import OwnerAlive


def _owner_holds(target, release: threading.Event, inside: threading.Event, order: list):
    """Intention: a living writer that holds the file's turn until told to let go."""
    def run():
        with MergeLock(target):
            order.append("owner in")
            inside.set()
            release.wait(timeout=30)
            order.append("owner out")
    worker = threading.Thread(target=run)
    worker.start()
    return worker


def _contender(target, order: list, **kwargs):
    def run():
        with MergeLock(target, **kwargs) as lock:
            order.append(("contender in", lock.held))
    worker = threading.Thread(target=run)
    worker.start()
    return worker


def test_no_writer_goes_ahead_unheld_while_the_holder_lives(tmp_path):
    """Intention: codex-467 probe 1 - a contender with no patience still waits for the living owner."""
    target = tmp_path / "prerequisites.json"
    release, inside, order = threading.Event(), threading.Event(), []
    owner = _owner_holds(target, release, inside, order)
    assert inside.wait(timeout=10)
    contender = _contender(target, order, wait_seconds=0.0)
    time.sleep(0.6)
    assert order == ["owner in"]
    release.set()
    owner.join(timeout=30)
    contender.join(timeout=30)
    assert order == ["owner in", "owner out", ("contender in", True)]
    assert not (tmp_path / "prerequisites.json.lock").exists()


def test_an_old_hold_of_a_living_writer_is_not_cleared(tmp_path):
    """Intention: codex-467 probe 2 - the hold file aged past the old 15-min bar; its owner lives, so it stays."""
    target = tmp_path / "kept_rows.pt"
    release, inside, order = threading.Event(), threading.Event(), []
    owner = _owner_holds(target, release, inside, order)
    assert inside.wait(timeout=10)
    lock = tmp_path / "kept_rows.pt.lock"
    old = time.time() - 901
    os.utime(lock, (old, old))
    contender = _contender(target, order)
    time.sleep(0.6)
    assert order == ["owner in"]
    release.set()
    owner.join(timeout=30)
    contender.join(timeout=30)
    assert order == ["owner in", "owner out", ("contender in", True)]


def test_a_writer_lets_go_only_of_its_own_hold(tmp_path):
    """Intention: if a newer writer's mark is on the hold file when an older writer ends, the newer hold stays."""
    target = tmp_path / "prerequisites.json"
    lock = tmp_path / "prerequisites.json.lock"
    with MergeLock(target) as first:
        assert first.held
        newer = HoldMark(os.getpid(), threading.get_ident(), "newer-writer")
        lock.write_text(newer.text(), encoding="ascii")
    assert lock.exists()
    assert HoldMark.read(lock.read_text(encoding="ascii")).name == "newer-writer"


def test_a_hold_left_by_an_ended_process_is_cleared(tmp_path):
    """Intention: the writer's process has ended (a crash) - its hold no longer blocks the next save."""
    ended = subprocess.Popen([sys.executable, "-c", "pass"])
    ended.wait(timeout=30)
    assert not OwnerAlive().process(ended.pid)
    target = tmp_path / "prerequisites.json"
    (tmp_path / "prerequisites.json.lock").write_text(HoldMark(ended.pid, 1, "crashed").text(), encoding="ascii")
    started = time.monotonic()
    with MergeLock(target) as lock:
        assert lock.held
    assert time.monotonic() - started < 5
    assert not (tmp_path / "prerequisites.json.lock").exists()
    assert list(tmp_path.glob("*.gone-*")) == []


def test_a_hold_left_by_an_ended_thread_of_this_process_is_cleared(tmp_path):
    """Intention: a thread of this process that ended holding is gone; its hold is cleared at once."""
    finished = threading.Thread(target=lambda: None)
    finished.start()
    finished.join()
    dead_id = finished.ident
    target = tmp_path / "prerequisites.json"
    (tmp_path / "prerequisites.json.lock").write_text(HoldMark(os.getpid(), dead_id, "gone").text(),
                                                      encoding="ascii")
    if any(t.ident == dead_id for t in threading.enumerate()):
        return  # the system gave the id to a living thread; nothing to check this time
    with MergeLock(target, wait_seconds=1) as lock:
        assert lock.held


def test_a_living_pid_born_at_another_time_is_taken_as_reused(tmp_path):
    """Intention: a pid that lives but whose process was born at another time than the hold's writer is a pid the
    system gave to a new process; the hold is cleared at once. (Before BUILD_LOG 1648 this was guessed from an hour
    of age, which also cleared living writers - codex-469, muse-1781.)"""
    target = tmp_path / "prerequisites.json"
    lock = tmp_path / "prerequisites.json.lock"
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        time.sleep(0.3)
        born = OwnerAlive().born(other.pid)
        if born is None:
            return  # this system cannot say when a process was born; nothing to check here
        lock.write_text(HoldMark(other.pid, 1, "reused", born=born - 100).text(), encoding="ascii")
        started = time.monotonic()
        with MergeLock(target) as held:
            assert held.held
        assert time.monotonic() - started < 5
    finally:
        other.kill()
        other.wait(timeout=30)


def test_this_process_is_alive_and_an_ended_one_is_not():
    """Intention: OwnerAlive asks without touching - this process lives; a finished child does not."""
    alive = OwnerAlive()
    assert alive.process(os.getpid())
    ended = subprocess.Popen([sys.executable, "-c", "pass"])
    ended.wait(timeout=30)
    assert not alive.process(ended.pid)
    assert not alive.process(0)
