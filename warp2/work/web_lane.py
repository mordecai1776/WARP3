# WARP3/warp2/work/web_lane.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/web_lane.py
#  Used by   : warp2/run.py (`web` runs the lane; `go` keeps one running
#              beside the card lane through WebKeeper).
#  Uses      : warp2/record/quiet.py (no console window, 2026-10-08),
#               warp2/work/loop.py (Loop, with lane=web — the same doors for
#              warp2/work/card_beat.py (gone — the card lane that started it has died),
#              doing and settling a unit), warp2/work/lanes.py (Lane, WebBeat),
#              warp2/research/look.py (web_fetcher), warp2/record/locks.py
#              (one web lane per workspace), warp2/record/processes.py
#              (registered, so ALL_STOP ends it with everything else),
#              warp2/record/stop.py (Halt), warp2/record/heartbeat.py
#              (BEAT_SECONDS, SILENT_SECONDS); stdlib subprocess, sys, time.
#  Description:
#    The web lane as a process: research items, new questions and the
#    dataset search, while the card lane builds and trains. `run` is the
#    lane itself. WebKeeper lives in the card lane's process and keeps one
#    web lane running: it starts it, and starts it again when it has ended and
#    its beat has gone quiet — waiting longer each time it ends quickly, so a
#    lane that cannot start is not started over and over.
#  User intention (Andrew):
#    2026-09-24: "plan it out first and make sure that it will work and be the
#    best that can be done" — then "ya go on and do so". And: "there should
#    not be a time out just a check to make sure it is still running", and
#    "if everything fails then it tries again with more and more time".
# ============================================================================
from __future__ import annotations

import subprocess
import sys
import threading
import time
from pathlib import Path
from warp2.record.quiet import quiet
from warp2.record.swallowed import noted


def run(root, state) -> int:
    """Run the web lane until ALL_STOP; 0 when it ends cleanly.

    Intention: one web lane per workspace — a second one says so and leaves.
    """
    from warp2.record.locks import Held, Lock, close_handles
    from warp2.record.processes import Processes
    from warp2.record.stop import Halt
    state = Path(state)
    if Halt(state).raised():
        print("ALL_STOP is raised — the web lane will not start.", flush=True)
        return 0
    ownership = Lock(state.resolve() / "lanes" / "web_runner", seconds=0)
    try:
        ownership.__enter__()
    except Held:
        print("a web lane is already running for this workspace.", flush=True)
        return 0
    board = Processes()
    try:
        board.register("web")
    except Exception as exc:
        noted("warp2/work/web_lane.py:run", exc)
    try:
        return _run_owned(Path(root), state)
    finally:
        try:
            board.unregister()
        except Exception as exc:
            noted("warp2/work/web_lane.py:run", exc)
        ownership.__exit__(None, None, None)
        close_handles()


def _run_owned(root: Path, state: Path) -> int:
    """Intention: the beat runs for as long as the loop does, and is taken away when it ends."""
    from warp2.research.look import web_fetcher
    from warp2.work.lanes import Lane
    from warp2.work.loop import Loop
    lane = Lane("web", state)
    lane.beat.beat()
    lane.beat.keep_beating()
    machine = Loop(root, state, run_id="web", fetch=web_fetcher, lane=lane)
    try:
        print("web lane running: research, new questions, the dataset search.", flush=True)
        # Intention (2026-09-25): A WEB LANE IS NEVER LEFT ALONE. When the card
        # lane that started it has died (its beat left behind and silent), this
        # lane ends at the next boundary instead of working on by itself —
        # measured that morning: the runner stopped at 07:44 and the web lane
        # kept going (warp2/work/card_beat.py).
        from warp2.work.card_beat import gone
        report = machine.run(passes=0, index_first=False,
                             boundary=lambda: "the card lane is gone" if gone(state) else "")
        print(f"web lane stopped: {report['reason']}; closed {report['closed']}.", flush=True)
        return 0
    finally:
        # Intention (BUILD_LOG 940): the run is over, so the process ends — as the card lane's does (934); seen
        # 2026-10-29 21:42 UTC: this lane's run ended and its process stayed, beatless, until the keeper was taught
        # to end it. The code is 0: a web lane's end is never a reload.
        from warp2.control.ending import Ending
        Ending(state, 0).start()
        lane.beat.stop()
        machine.close()


class WebKeeper:
    """Keeps one web lane running beside the card lane."""

    def __init__(self, root, state) -> None:
        """Intention: set up the beat, the child process slot, the restart pause and the lock that
        keeps one start at a time.
        """
        from warp2.record.heartbeat import BEAT_SECONDS
        from warp2.work.lanes import WebBeat
        self.root = Path(root)
        self.state = Path(state)
        self.beat = WebBeat(self.state)
        self.child = None
        self.began = 0.0
        # Intention: how long to wait before starting again after a quick end —
        # from one beat, doubling each time it ends before it was ever settled.
        self.pause = float(BEAT_SECONDS)
        self.next_try = 0.0
        # Intention (2026-10-04): asked from the card beat's thread and between
        # passes, so one check at a time — never two lanes started at once.
        self.lock = threading.Lock()
        self.stopped = False

    def log_path(self) -> Path:
        """Intention: what the web lane says goes here, so a person can read it."""
        return self.state / "lanes" / "web.log"

    def start(self) -> None:
        """Intention: start the web lane as its own process, speaking into its log."""
        self.log_path().parent.mkdir(parents=True, exist_ok=True)
        log = self.log_path().open("a", encoding="utf-8")
        self.child = subprocess.Popen(
            [sys.executable, "-m", "warp2.run", "web", "--root", str(self.root),
             "--state", str(self.state)],
            cwd=str(self.root), stdout=log, stderr=subprocess.STDOUT, **quiet())
        log.close()
        self.began = time.monotonic()
        print(f"web lane started (process {self.child.pid}); it writes to {self.log_path()}", flush=True)

    def check(self) -> str:
        """Start the web lane if it is not there; "" always — it never ends the card lane.

        Intention: ASKED BETWEEN PASSES, AND EVERY CARD BEAT (2026-10-04). A lane that is running, or whose beat
        is still fresh, is left alone. One that has ended quickly is started
        again after a pause that doubles each time; one that ran long enough
        to be settled resets the pause.
        """
        with self.lock:
            return self._check()

    def _check(self) -> str:
        """Intention: `check` itself, under the keeper's lock."""
        from warp2.record.heartbeat import BEAT_SECONDS, SILENT_SECONDS
        from warp2.record.stop import Halt
        if self.stopped or Halt(self.state).raised():
            return ""
        if self.child is not None and self.child.poll() is None:
            # Intention (BUILD_LOG 940): A CHILD THAT IS THERE BUT NOT BEATING IS NOT RUNNING. Measured 2026-10-29
            # 21:42-22:00 UTC: the web lane's run ended on an error, its beat was taken away, and the process stayed
            # (nothing exited) — this check saw a live child and left it for ever, with no web lane working. Past
            # the silence bound with no beat, and after it has had the bound to start (`began`), the child is ended
            # and the usual start-again path below runs; a lane still starting up is left alone.
            from warp2.record.heartbeat import SILENT_SECONDS as _SILENT
            if self.beat.alive() or time.monotonic() - self.began <= float(_SILENT):
                return ""
            self._end_silent_child()
        if self.beat.alive():
            return ""
        now = time.monotonic()
        if self.child is not None:
            lived = now - self.began
            self.pause = (float(BEAT_SECONDS) if lived > float(SILENT_SECONDS)
                          else 2.0 * self.pause)
            self.next_try = now + self.pause
            print(f"web lane ended (code {self.child.returncode}); starting it again "
                  f"in {self.pause:.0f} s", flush=True)
            self.child = None
        if now >= self.next_try:
            self.start()
        return ""

    def _end_silent_child(self) -> None:
        """Intention (BUILD_LOG 940): end a child that has stopped beating — asked to end, then made to after the
        silence bound; what it did is written where its log is read."""
        from warp2.record.heartbeat import SILENT_SECONDS
        print(f"web lane (process {self.child.pid}) stopped beating; ending it", flush=True)
        try:
            self.child.terminate()
            self.child.wait(timeout=float(SILENT_SECONDS))
        except subprocess.TimeoutExpired:
            self.child.kill()
            try:
                self.child.wait(timeout=float(SILENT_SECONDS))
            except subprocess.TimeoutExpired:
                pass
        except OSError:
            pass

    def stop(self) -> None:
        """Intention: end the web lane with the card lane, so no lane is left alone; no check starts one after this."""
        with self.lock:
            self.stopped = True
        if self.child is not None and self.child.poll() is None:
            self.child.terminate()
            from warp2.record.heartbeat import SILENT_SECONDS
            try:
                self.child.wait(timeout=float(SILENT_SECONDS))
            except subprocess.TimeoutExpired:
                self.child.kill()
