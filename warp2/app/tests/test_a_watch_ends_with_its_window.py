# WARP3/warp2/app/tests/test_a_watch_ends_with_its_window.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/tests/test_a_watch_ends_with_its_window.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/app/ui_stall.py (keep_watch).
#  Description:
#    The window's freeze watch ends when the window it watches is gone - the beat stopped, the watcher told to
#    leave, and the application holding no watch - so a closed window leaves nothing behind that takes the stack
#    of other threads. A newer watch ends the one before it the same one way.
#    NOTHING QT IS MADE HERE AND NO THREAD IS STARTED: the timer, the thread and the window are stand-ins. A test
#    that made real ones left a watcher and a given-up timer behind, and the app test folder died 46 tests later
#    in a garbage collection (BUILD_LOG 2987). What is being tested is the wiring, which the stand-ins show whole.
#  User intention (Andrew): the window never freezes the thing it watches; nothing left running that nobody asked
#    for.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import pytest


class Timer:
    """Intention: a stand-in for the beat's timer - started, stopped, and asked whether it runs."""

    def __init__(self, _parent=None) -> None:
        """Intention: not running, no pace set, nothing connected."""
        self.running = False
        self.pace = 0
        self.on = None

    def setInterval(self, pace: int) -> None:  # noqa: N802 - Qt's own name
        """Intention: the pace the beat is asked to keep."""
        self.pace = int(pace)

    def interval(self) -> int:
        """Intention: the pace, as the first line of the record says it."""
        return self.pace

    def start(self) -> None:
        """Intention: the beat runs."""
        self.running = True

    def stop(self) -> None:
        """Intention: the beat stops."""
        self.running = False

    def isActive(self) -> bool:  # noqa: N802 - Qt's own name
        """Intention: whether the beat runs."""
        return self.running

    @property
    def timeout(self):
        """Intention: what the beat is connected to, kept so nothing is lost on the way."""
        return SimpleNamespace(connect=lambda call: setattr(self, "on", call))


class Thread:
    """Intention: a stand-in for the watcher - made and told to start, never run."""

    def __init__(self, *_said, **_named) -> None:
        """Intention: nothing runs."""
        self.started = False

    def start(self) -> None:
        """Intention: said to have started, so keep_watch goes on as it does live."""
        self.started = True


class Window:
    """Intention: a stand-in for the window - it can say it is gone, once."""

    def __init__(self) -> None:
        """Intention: nobody is listening yet."""
        self.listeners: list = []
        self.destroyed = SimpleNamespace(connect=self.listeners.append)

    def gone(self) -> None:
        """Intention: the window is gone - everything listening is told, as Qt tells it."""
        for call in list(self.listeners):
            call()


@pytest.fixture
def watching(monkeypatch, tmp_path):
    """Intention: keep_watch with its timer, its thread and its screen stood in for, and an application to hold
    the watch on."""
    import PySide6.QtCore as core
    from warp2.app import ui_stall
    monkeypatch.setattr(core, "QTimer", Timer)
    monkeypatch.setattr(ui_stall.threading, "Thread", Thread)
    app = SimpleNamespace(primaryScreen=lambda: None, _warp_ui_stall=None)
    return ui_stall, app, tmp_path


def test_the_watch_ends_when_its_window_is_gone(watching):
    """Intention: the window gone, the beat is stopped, the watcher is told to leave, and the application holds no
    watch of a window that is not there."""
    ui_stall, app, home = watching
    window = Window()
    ui_stall.keep_watch(app, home / "state", window=window)
    watch = app._warp_ui_stall
    assert watch["timer"].isActive() and not watch["leave"].is_set()
    window.gone()
    assert watch["leave"].is_set(), "the watcher is told to leave"
    assert not watch["timer"].isActive(), "the beat is stopped"
    assert app._warp_ui_stall is None, "the application holds no watch of a window that is gone"


def test_a_newer_watch_ends_the_one_before_it(watching):
    """Intention: a window made again on a reload ends the watch before it, by the one way a watch is ended."""
    ui_stall, app, home = watching
    ui_stall.keep_watch(app, home / "one", window=Window())
    first = app._warp_ui_stall
    replaced = ui_stall.keep_watch(app, home / "two", window=Window())
    second = app._warp_ui_stall
    assert replaced is True and second is not first
    assert first["leave"].is_set() and not first["timer"].isActive(), "the watch before it was ended"
    assert second["timer"].isActive() and not second["leave"].is_set()
    second["end"]()
    assert second["leave"].is_set() and app._warp_ui_stall is None


def test_the_stacks_are_written_without_walking_one_python_frame(tmp_path):
    """Intention (BUILD_LOG 2992): the real stack reader writes every thread's stack with faulthandler and gives
    back one line pointing at the file - no Python frame is walked, which is what killed the process."""
    import threading
    from warp2.app.ui_stall import WHERE, _dumps_where, _others
    where = tmp_path / WHERE
    said = _dumps_where(where)(threading.get_ident())
    assert said and said[0].startswith(WHERE)
    written = where.read_text(encoding="utf-8", errors="replace")
    assert "the window's thread went quiet" in written and "most recent call first" in written
    # Intention: the other threads are NAMED, never walked; the watcher asking is not one of them.
    names = _others(threading.get_ident())
    assert all(isinstance(name, str) for name in names)
    assert threading.current_thread().name not in names


def test_a_watch_with_no_reader_given_takes_no_stack():
    """Intention: a watch made with no stack reader takes none - the one a window uses is made by keep_watch."""
    from warp2.app.ui_stall import NOTICED, StallWatch
    now = [0.0]
    watch = StallWatch(1, clock=lambda: now[0], machine=dict, others=lambda thread: [])
    watch.beat()
    now[0] = NOTICED + NOTICED
    watch.look()
    assert watch._open is not None and watch._open["stacks"][0]["stack"] == []
