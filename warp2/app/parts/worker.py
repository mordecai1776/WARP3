# WARP3/warp2/app/parts/worker.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/parts/worker.py
#  Used by   : warp2/app/pages/{knowledge,webs,make,problems,pictures,games,system}.py.
#  Uses      : PySide6.QtCore (QObject, QRunnable, QThreadPool, Signal).
#  Description:
#    One slow job run off the window's thread, its answer handed back on it:
#    `later(work, then)` runs work() in the pool and calls then(answer) on the
#    window's thread, or shows the error. So a page never freezes while it
#    reads the store.
#  User intention (Andrew): the window never freezes the thing it watches,
#    nor itself.
# ============================================================================
from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Said(QObject):
    """The answer, carried back to the window's thread."""

    done = Signal(object)
    failed = Signal(str)


class _Job(QRunnable):
    """One job in the pool."""

    def __init__(self, work) -> None:
        """Intention: the work, and where its answer goes."""
        super().__init__()
        self.work = work
        self.said = _Said()

    def run(self) -> None:
        """Intention: the work done; its answer or its error sent back."""
        try:
            answer = self.work()
        except Exception as exc:
            self._say(self.said.failed, f"{type(exc).__name__}: {exc}")
            return
        self._say(self.said.done, answer)

    @staticmethod
    def _say(signal, what) -> None:
        """Intention: the answer sent back — unless the window has already gone (closing), when there is no one to tell."""
        try:
            signal.emit(what)
        except RuntimeError:
            return


_KEEP: set = set()


def _readers() -> QThreadPool:
    """Intention (BUILD_LOG 2551; Andrew, 2026-12-02 22:52: "Let's have the window take first priority"): THE
    WINDOW'S READS, ONE AT A TIME AND BEHIND ITS OWN THREAD. Python runs one thread at a time, so every reader that
    is working takes an equal turn with the window's own thread: with k readers the window draws at 1/(k+1) of
    its speed. Measured 2026-12-02 22:43 with five to seven readers going: making the window took 20.8 s. With
    one reader the window never has less than half, and nothing is read any slower for it - the readers were
    only ever taking turns with each other. The reader's thread also stands behind the window's for the
    processor. The pool is the application's own, set each time it is asked for (a setting is not a count kept)."""
    from PySide6.QtCore import QThread
    pool = QThreadPool.globalInstance()
    pool.setMaxThreadCount(1)  # fault: ok one reader is what the reasoning above gives, not a size picked
    pool.setThreadPriority(QThread.Priority.LowPriority)
    return pool


_QUICK: list = []   # Intention: the quick reading's own pool, made once for the process (kept across a window made again)


def _quick_reader() -> QThreadPool:
    """Intention (BUILD_LOG 2551): THE LIVE READING HAS A READER OF ITS OWN. With one reader for everything, the
    reading that says what the warp is doing now waited behind whatever slow read was going - found by the
    window's own test (a slow store must not freeze the live reading). So there are two readers at most: the
    window never has less than a third, and the live reading never waits on a slow one."""
    from PySide6.QtCore import QThread
    if not _QUICK:
        pool = QThreadPool()
        pool.setMaxThreadCount(1)  # fault: ok one reader, by the same reasoning as the readers above
        pool.setThreadPriority(QThread.Priority.LowPriority)
        _QUICK.append(pool)
    return _QUICK[0]


def later(work, then, failed=None, quick: bool = False) -> None:
    """Intention: work() off the window's thread; then(answer) on it; failed(words) if it fell over. `quick`: the
    reading that says what the warp is doing now - it has a reader of its own, so it never waits behind a slow
    read (BUILD_LOG 2551)."""
    job = _Job(work)
    _KEEP.add(job.said)
    job.said.done.connect(then)
    job.said.done.connect(lambda _a, s=job.said: _KEEP.discard(s))
    job.said.failed.connect(lambda w, s=job.said: _KEEP.discard(s))
    if failed is not None:
        job.said.failed.connect(failed)
    (_quick_reader() if quick else _readers()).start(job)
