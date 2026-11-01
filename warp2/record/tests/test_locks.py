# WARP2/warp2/record/tests/test_locks.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_locks.py
#  Used by   : pytest.
#  Uses      : warp2/record/locks.py; stdlib subprocess, for a REAL second
#              process — a cross-process lock tested inside one process proves
#              nothing about the thing it is for.
#  Description:
#    The mutex held to four things: two processes cannot both have it, waiting
#    happens in the OS, nesting in one thread does not deadlock, and a swept
#    lock is never one somebody holds.
#  User intention (Andrew):
#    "One owner touches a shared file at a time, no matter which valid doorway
#    reached the storage layer."
# ============================================================================
from __future__ import annotations

import subprocess
import sys
import threading
import time

import pytest

from warp2.record import locks
from warp2.record.locks import Held, Lock, close_handles, lock_path, sweep

# A second process that takes the lock, says so, waits, and lets go.
HOLDER = """
import os, sys, time
os.environ["WARP2_RUNTIME_DIR"] = sys.argv[1]
sys.path.insert(0, sys.argv[3])
from warp2.record.locks import Lock
with Lock(sys.argv[2]):
    print("held", flush=True)
    time.sleep(float(sys.argv[4]))
print("let go", flush=True)
"""


@pytest.fixture(autouse=True)
def _own_runtime(tmp_path, monkeypatch):
    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "runtime"))
    close_handles()
    yield
    close_handles()


def _tree() -> str:
    from pathlib import Path
    return str(Path(locks.__file__).resolve().parents[2])


def test_two_processes_cannot_both_have_it(tmp_path, monkeypatch):
    """THE ONLY TEST THAT PROVES THE THING IT IS FOR.

    Intention: a cross-process lock tested inside one process proves nothing —
    a thread lock would pass it. This starts a real second interpreter, waits
    until it says it has the lock, and asserts this process cannot take it.
    """
    resource = tmp_path / "shared.jsonl"
    resource.write_text("", encoding="utf-8")
    other = subprocess.Popen(
        [sys.executable, "-c", HOLDER, str(tmp_path / "runtime"), str(resource),
         _tree(), "2.5"],
        stdout=subprocess.PIPE, text=True)
    try:
        assert other.stdout.readline().strip() == "held"
        started = time.monotonic()
        with pytest.raises(Held):
            with Lock(resource, seconds=0.6):
                raise AssertionError("two processes both took one lock")
        waited = time.monotonic() - started
        # AND THE DEADLINE IS THE DEADLINE. The first version of this test
        # reported that two processes both held one lock; they had not — the
        # second had simply waited out the first, because `flock(LOCK_EX)` on
        # POSIX blocks with no timeout at all, and the test could not tell the
        # difference. A caller that asked to wait 0.6 seconds must not wait for
        # the other process to finish.
        assert 0.5 <= waited < 1.5, f"waited {waited:.2f}s for a 0.6s deadline"
    finally:
        other.wait(timeout=20)


def test_it_is_granted_the_moment_the_other_lets_go(tmp_path):
    """POLLING STARVES, AND IT WAS MEASURED STARVING.

    Intention: WARP's loop backed off to a 250 ms sleep, so a holder that took
    and released the lock faster than that was never once observed to be free —
    seven waits, one of them a deliberate 600 seconds, and not a single
    acquisition. Waiting in the OS means the byte arrives when it frees.
    """
    resource = tmp_path / "shared.jsonl"
    resource.write_text("", encoding="utf-8")
    other = subprocess.Popen(
        [sys.executable, "-c", HOLDER, str(tmp_path / "runtime"), str(resource),
         _tree(), "1.0"],
        stdout=subprocess.PIPE, text=True)
    try:
        assert other.stdout.readline().strip() == "held"
        started = time.monotonic()
        with Lock(resource, seconds=20.0):
            waited = time.monotonic() - started
        assert 0.5 < waited < 15.0, f"waited {waited:.2f}s"
    finally:
        other.wait(timeout=25)


def test_nesting_in_one_thread_does_not_deadlock(tmp_path):
    # Intention: the store holds a lock beneath an action that already holds
    # it. Taking a byte you already hold is a no-op or a deadlock depending on
    # the platform, and neither is something a caller should have to know.
    resource = tmp_path / "shared.jsonl"
    with Lock(resource):
        with Lock(resource):
            with Lock(resource):
                pass
    # And it is genuinely released at the end, not still held by the count.
    with Lock(resource, seconds=1.0):
        pass


def test_two_threads_take_turns(tmp_path):
    resource = tmp_path / "shared.jsonl"
    order = []

    def worker(name):
        with Lock(resource, seconds=10.0):
            order.append(f"{name} in")
            time.sleep(0.15)
            order.append(f"{name} out")

    threads = [threading.Thread(target=worker, args=(name,)) for name in "ab"]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    # Nobody was inside while somebody else was.
    assert order[0].endswith("in") and order[1].endswith("out")
    assert order[2].endswith("in") and order[3].endswith("out")


def test_two_spellings_of_one_file_take_one_lock(tmp_path):
    """Intention: two spellings taking two locks is exactly how a shared file
    ends up with two owners who each believe they are alone."""
    resource = tmp_path / "shared.jsonl"
    resource.write_text("", encoding="utf-8")
    other = tmp_path / "sub" / ".." / "shared.jsonl"
    (tmp_path / "sub").mkdir()
    assert lock_path(resource) == lock_path(other)


def test_a_lock_somebody_holds_is_never_swept(tmp_path):
    """THE SAFETY IS THE OPERATING SYSTEM'S, AND IT IS MEASURED, NOT ASSUMED.

    Intention: deleting a lock somebody holds is not untidiness, it is a
    correctness break. The sweeper takes each lock without waiting before it
    removes the file — if anybody holds it, the probe fails and the file is
    left exactly where it is.
    """
    resource = tmp_path / "shared.jsonl"
    resource.write_text("", encoding="utf-8")
    other = subprocess.Popen(
        [sys.executable, "-c", HOLDER, str(tmp_path / "runtime"), str(resource),
         _tree(), "2.5"],
        stdout=subprocess.PIPE, text=True)
    try:
        assert other.stdout.readline().strip() == "held"
        close_handles()          # this process is not the one holding it
        swept = sweep(days=0.0)
        assert swept["removed"] == 0
        assert swept["held"] >= 1
        assert lock_path(resource).exists()
    finally:
        other.wait(timeout=20)


def test_a_lock_nobody_holds_and_nobody_touched_is_swept(tmp_path):
    # Intention: 37,983 one-byte files on WARP's live machine, the oldest over
    # a month old, because a lock file is the lock's identity and is never
    # removed by its holder.
    import os
    resource = tmp_path / "old.jsonl"
    with Lock(resource):
        pass
    close_handles()
    path = lock_path(resource)
    old = time.time() - 40 * 86400
    os.utime(path, (old, old))
    swept = sweep(days=3.0)
    assert swept["removed"] == 1
    assert not path.exists()


def test_a_sweep_is_bounded(tmp_path):
    # Intention: a sweep with no bound is a pause nobody asked for in the
    # middle of somebody's run.
    import os
    for index in range(12):
        with Lock(tmp_path / f"r{index}.jsonl"):
            pass
    close_handles()
    old = time.time() - 40 * 86400
    for path in locks.lock_dir().glob("*.lock"):
        os.utime(path, (old, old))
    assert sweep(days=3.0, budget=5)["removed"] == 5
    assert sweep(days=3.0, budget=99)["removed"] == 7


def test_the_lock_home_is_off_the_synced_tree(tmp_path, monkeypatch):
    """Intention: WARP wrote locks into a OneDrive-backed folder and it was an
    incident of its own — two lock homes at once, one file holding a lock of
    the same hashed name in both."""
    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "elsewhere"))
    assert str(tmp_path / "elsewhere") in str(locks.lock_dir())
    assert "lock" in lock_path(tmp_path / "a.jsonl").name or \
        lock_path(tmp_path / "a.jsonl").suffix == ".lock"
