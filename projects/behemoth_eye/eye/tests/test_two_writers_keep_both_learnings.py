# WARP3/projects/behemoth_eye/eye/tests/test_two_writers_keep_both_learnings.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_two_writers_keep_both_learnings.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/merge_lock.py (MergeLock; codex-467 owner checks in
#              test_merge_lock_owner.py), eye/warp_eye.py (WarpEye.save_prerequisites,
#              _prerequisites_to_save, _read_json, _atomic), eye/prerequisites.py
#              (PrerequisiteBook); threading.
#  Description:
#    Two writers that save the parts book at the same moment both keep what
#    they learned: the second one merges onto the first one's file, not onto
#    the older file it would otherwise have read before the first one wrote.
#    The old code (no hold) kept only the later writer's links.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    codex-465 / BUILD_LOG 1639: prerequisites.json and the kept rows were read,
#    merged and written with no hold, so two writers could drop learning.
# ============================================================================
from __future__ import annotations

import json
import threading
import time
from types import SimpleNamespace

from projects.behemoth_eye.eye.merge_lock import MergeLock


def _writer(home, whole, parts, slow_read_seconds):
    """Intention: a stand-in Eye with the real parts book and the real save, whose read of the file is slow.

    The slow read is where two writers overlap in the warp: both read the old file before either writes.
    """
    from projects.behemoth_eye.eye.prerequisites import PrerequisiteBook
    from projects.behemoth_eye.eye.warp_eye import WarpEye

    book = PrerequisiteBook()
    book.link(whole, parts)
    eye = SimpleNamespace(home=home, eye=SimpleNamespace(prerequisites=book))

    def slow_read(name, empty):
        value = WarpEye._read_json(eye, name, empty)
        time.sleep(slow_read_seconds)
        return value

    eye._read_json = slow_read
    eye._prerequisites_to_save = lambda: WarpEye._prerequisites_to_save(eye)
    return eye


def test_two_parts_book_saves_at_once_keep_both_links(tmp_path):
    """Intention: each writer linked a different whole; after both save at once, the file holds both."""
    from projects.behemoth_eye.eye.warp_eye import WarpEye

    (tmp_path / "prerequisites.json").write_text(json.dumps({"old": ["kept"]}), encoding="utf-8")
    first = _writer(tmp_path, "cat", ["ear", "tail"], 0.6)
    second = _writer(tmp_path, "car", ["wheel"], 0.6)
    errors = []

    def save(eye):
        try:
            WarpEye.save_prerequisites(eye)
        except Exception as exc:  # noqa: BLE001 - the failure is what the test reports
            errors.append(exc)

    workers = [threading.Thread(target=save, args=(eye,)) for eye in (first, second)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=60)
    assert errors == []
    kept = json.loads((tmp_path / "prerequisites.json").read_text(encoding="utf-8"))
    assert kept.get("old") == ["kept"]
    assert kept.get("cat") == ["ear", "tail"]
    assert kept.get("car") == ["wheel"]
    assert list(tmp_path.glob("*.lock")) == []
    assert list(tmp_path.glob("*.tmp")) == []


def test_the_hold_is_one_at_a_time_and_let_go_after(tmp_path):
    """Intention: while one writer holds a file's turn, another waits; after, the hold file is gone."""
    target = tmp_path / "kept_rows.pt"
    order = []
    inside = threading.Event()

    def first():
        with MergeLock(target):
            order.append("first in")
            inside.set()
            time.sleep(0.4)
            order.append("first out")

    def second():
        inside.wait(timeout=10)
        with MergeLock(target):
            order.append("second in")

    workers = [threading.Thread(target=first), threading.Thread(target=second)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=30)
    assert order == ["first in", "first out", "second in"]
    assert not (tmp_path / "kept_rows.pt.lock").exists()


def test_a_hold_left_by_a_dead_writer_is_cleared(tmp_path):
    """Intention: a hold whose writer's process has ended (it crashed) does not block the next save."""
    target = tmp_path / "prerequisites.json"
    stale = tmp_path / "prerequisites.json.lock"
    import os
    import subprocess
    import sys
    ended = subprocess.Popen([sys.executable, "-c", "pass"])
    ended.wait(timeout=30)
    stale.write_text(f"{ended.pid} 1 crashed 0", encoding="utf-8")
    old = time.time() - 3600
    os.utime(stale, (old, old))
    started = time.monotonic()
    with MergeLock(target) as lock:
        assert lock.held
    assert time.monotonic() - started < 5
    assert not stale.exists()


def test_a_save_that_asks_again_for_its_own_hold_does_not_wait_on_itself(tmp_path):
    """Intention: the same thread asking twice goes straight through; the hold is let go once, at the outer end."""
    target = tmp_path / "prerequisites.json"
    started = time.monotonic()
    with MergeLock(target, wait_seconds=5):
        with MergeLock(target, wait_seconds=5) as inner:
            assert inner.nested
        assert (tmp_path / "prerequisites.json.lock").exists()
    assert time.monotonic() - started < 2
    assert not (tmp_path / "prerequisites.json.lock").exists()


def test_a_hold_file_cut_off_while_being_made_is_cleared(tmp_path):
    """Intention: a hold file with no readable mark, older than the moment it takes to mark one, was cut off while
    being made; it is cleared. (Before codex-467 / BUILD_LOG 1644 a writer went ahead unheld after a wait instead;
    that is what could lose learning, so it no longer does.)"""
    import os
    target = tmp_path / "prerequisites.json"
    lock = tmp_path / "prerequisites.json.lock"
    lock.write_text("busy", encoding="utf-8")
    old = time.time() - 120
    os.utime(lock, (old, old))
    with MergeLock(target, wait_seconds=0.3) as held:
        assert held.held
    assert not lock.exists()
