# WARP3/warp2/app/ui_stall.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/ui_stall.py
#  Used by   : warp2/app/window.py (WarpWindow: `keep_watch` once for the application).
#  Uses      : PySide6 (QTimer, only in `keep_watch`); psutil (free memory, this process's page faults);
#              stdlib json, sys, threading, time, traceback, pathlib.
#  Description:
#    THE WINDOW SAYS WHEN IT FROZE, FOR HOW LONG, AND WHERE. A timer on the window's own thread beats; a small
#    thread beside it watches the beats. When the window's thread has not beaten for longer than a person
#    notices, the watcher takes that thread's stack - again each time the silence doubles - and when the beats
#    come back it writes one line: how long, the stacks, the machine's free memory at the worst of it, and how
#    many pages this process had to read back from disk during it. A freeze that is the window's own work shows
#    the same line of the tree in every stack; a freeze that is the machine reading the window's memory back from
#    the page file shows many page reads and stacks anywhere.
#    The lines of this window's own run are in state/diagnostics/ui_stalls.jsonl; the run before is kept beside it
#    (ui_stalls.before.jsonl), and older runs are not kept.
#  Seen (2026-12-02 22:19-22:26): 258 to 525 MB free of 16,043; 46 GB committed; the window held 4.7 GB with 365 MB
#    of it in memory. Nothing in the tree recorded a freeze of the window, so its cause could only be guessed.
#  User intention (Andrew, 2026-12-02 22:19): "I thought we had already finished the moment to moment ram system
#    why is the gui still freezing up."
# ============================================================================
"""The window's own record of when it froze, for how long, and where its thread was."""
from __future__ import annotations

import json
import sys
import threading
import time
import traceback
from pathlib import Path

# Intention: the shortest silence of the window's thread a person notices as a freeze. Below it nothing is written.
NOTICED = 0.25  # fault: ok a fact about people (a quarter of a second is felt as a hitch), not a limit on the work
FILE, BEFORE = "ui_stalls.jsonl", "ui_stalls.before.jsonl"


def _stack_of(thread_id: int) -> list:
    """Intention: where that thread is now, as the lines of this tree (the file and line, innermost last)."""
    frame = sys._current_frames().get(thread_id)
    if frame is None:
        return []
    return [f"{Path(row.filename).name}:{row.lineno} {row.name}" for row in traceback.extract_stack(frame)]


def _machine() -> dict:
    """Intention: the machine's free memory and this process's page faults so far; empty when they cannot be read."""
    try:
        import psutil
        own = psutil.Process().memory_info()
        return {"free_mb": int(psutil.virtual_memory().available / 2 ** 20),
                "page_faults": int(getattr(own, "num_page_faults", 0)), "in_memory_mb": int(own.rss / 2 ** 20)}
    except Exception:  # fault: ok a machine that cannot be read leaves the stall written without these
        return {}


def _others(thread_id: int) -> list:
    """Intention (BUILD_LOG 2550): where every OTHER thread of the window is, innermost line of this tree only - a
    window's thread that is kept from running by another thread's work shows nothing in its own stack; the work is
    in theirs."""
    found, me = [], threading.get_ident()
    for other, frame in sys._current_frames().items():
        if other in (thread_id, me):                      # not the window's thread, and not the watcher asking
            continue
        rows = [row for row in traceback.extract_stack(frame) if "warp2" in row.filename or "projects" in row.filename]
        if rows:
            found.append(f"{Path(rows[-1].filename).name}:{rows[-1].lineno} {rows[-1].name}")
    return sorted(found)


class StallWatch:
    """Intention: the beats of the window's thread, and what is known of a silence while it lasts."""

    def __init__(self, thread_id: int, clock=time.monotonic, stack_of=_stack_of, machine=_machine,
                 others=_others) -> None:
        """Intention: whose beats these are; the last beat is now; no silence is being followed."""
        self.thread_id, self.clock, self.stack_of, self.machine = thread_id, clock, stack_of, machine
        self.others = others
        self.last = clock()
        self._open = None
        # Intention (BUILD_LOG 2549, found by its own test run on the PC): THE TWO THREADS NEVER TOUCH THE SILENCE AT
        # ONCE. The window's thread ended a silence while the watcher was in the middle of adding to it, the watcher
        # raised, and a watcher that has raised watches nothing again. One short hold covers a beat or a look.
        self._one_at_a_time = threading.Lock()

    def beat(self):
        """Intention: the window's thread is alive. If a noticed silence just ended, the line to write for it."""
        with self._one_at_a_time:
            now = self.clock()
            ended, self._open = self._open, None
            gap, self.last = now - self.last, now
        if ended is None:
            return None
        after = self.machine()
        ended.update(seconds=round(gap, 3), when=time.strftime("%Y-%m-%d %H:%M:%S"))
        if "page_faults" in after and "page_faults" in ended["at_start"]:
            ended["page_faults_during"] = after["page_faults"] - ended["at_start"]["page_faults"]
        return ended

    def look(self) -> None:
        """Intention: called beside the window's thread. Once the silence is noticed, its stack is taken; and
        again each time the silence has doubled, so a long freeze shows where it was all the way through."""
        if self.clock() - self.last < NOTICED:
            return
        # Intention: what is slow to read (the stack, the machine) is read before the hold, so a beat never waits on it.
        stack, seen, others = self.stack_of(self.thread_id), self.machine(), self.others(self.thread_id)
        with self._one_at_a_time:
            silent = self.clock() - self.last
            if silent < NOTICED:
                return                                   # the window beat while this was reading: no silence now
            if self._open is None:
                self._open = {"stacks": [], "next": NOTICED, "at_start": seen}
            if silent >= self._open["next"]:
                self._open["stacks"].append({"after": round(silent, 3), "stack": stack, "others": others,
                                             "free_mb": seen.get("free_mb")})
                self._open["next"] = silent * 2.0


class StallBook:
    """Intention: this run's stalls in one file; the run before kept beside it; nothing older."""

    def __init__(self, state) -> None:
        """Intention: the file is started fresh - the last run's lines move beside it, replacing the ones there."""
        self.home = Path(state) / "diagnostics"
        self.home.mkdir(parents=True, exist_ok=True)
        self.file = self.home / FILE
        if self.file.exists():
            self.file.replace(self.home / BEFORE)

    def write(self, line: dict) -> None:
        """Intention: one stall, one line; what the watch kept for itself (`next`) is not written."""
        row = {key: value for key, value in line.items() if key != "next"}
        with self.file.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")


def keep_watch(app, state, window=None) -> bool:
    """Intention: one watch for the application, made again with each window - a window made again on a reload is
    new code, so the watch before it is ended (its timer stopped, its watcher told to leave) and this one takes
    its place. Seen 2026-12-03: kept "once for the application", the first watch outlived three reloads, with a
    watcher that had already raised and was watching nothing. The beat is the screen's own refresh - the pace the
    window is asked to keep. True when a watch before this one was replaced.

    Intention (BUILD_LOG 2987): A WATCH ENDS WITH ITS WINDOW. Given the window it watches, the watch is ended when
    that window is gone - before, it only ended when a NEWER window replaced it, so a window that closed with none
    after it left a watcher taking the stack of every other thread of the process, at the screen's pace, for as
    long as the process lived. Measured in the app test folder, where four tests make a window: the last one's
    watcher ran through every test after it (a run took 118.6 s with it against 100.3 s without)."""
    before = getattr(app, "_warp_ui_stall", None)
    if before is not None:
        try:
            # Intention (BUILD_LOG 2987): ONE way to end a watch - the watch itself knows how (`end`).
            before["end"]()
        except Exception as trouble:  # noqa: BLE001 - an old watch that cannot be ended is said; the new one still starts
            from warp2.record.swallowed import noted
            noted("warp2/app/ui_stall.py:keep_watch.before", trouble)
    from PySide6.QtCore import QTimer
    screen = app.primaryScreen()
    refresh = float(screen.refreshRate()) if screen is not None and screen.refreshRate() > 0 else 1.0 / NOTICED
    watch, book = StallWatch(threading.get_ident()), StallBook(state)
    timer = QTimer(app)
    timer.setInterval(max(1, int(round(1000.0 / refresh))))

    def beaten() -> None:
        """Intention: on the window's thread - beat, and write the stall that just ended, if one did."""
        ended = watch.beat()
        if ended is not None:
            try:
                book.write(ended)
            except OSError as trouble:
                from warp2.record.swallowed import noted
                noted("warp2/app/ui_stall.py:keep_watch.beaten", trouble)

    leave = threading.Event()

    def watching() -> None:
        """Intention: beside the window's thread, at the same pace, until a newer watch takes its place."""
        while not leave.wait(1.0 / refresh):
            try:
                watch.look()
            except Exception as trouble:  # noqa: BLE001 - a look that breaks is said; the watching goes on
                from warp2.record.swallowed import noted
                noted("warp2/app/ui_stall.py:keep_watch.watching", trouble)

    timer.timeout.connect(beaten)
    timer.start()

    def ended() -> None:
        """Intention: this watch is over - the beat stops, the watcher leaves, and the application holds it no
        longer. Called when the window it watches is gone, and when a newer watch takes its place. The timer is
        stopped and left to its parent to free: giving it up here (deleteLater) put a Qt object with no owner in
        the way of the next garbage collection, and the app test folder died in one (BUILD_LOG 2987)."""
        timer.stop()
        leave.set()
        if getattr(app, "_warp_ui_stall", None) is not None and app._warp_ui_stall.get("leave") is leave:
            app._warp_ui_stall = None

    if window is not None:
        window.destroyed.connect(ended)
    # Intention: the first line of a run says the watch began and at what pace - so an empty record means "no
    # freeze", and cannot be mistaken for "not watching".
    book.write({"started": time.strftime("%Y-%m-%d %H:%M:%S"), "beat_ms": timer.interval(), "noticed_s": NOTICED})
    threading.Thread(target=watching, name="window-stall-watch", daemon=True).start()
    app._warp_ui_stall = {"watch": watch, "book": book, "timer": timer, "leave": leave, "end": ended}
    return before is not None
