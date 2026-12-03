# WARP3/warp2/train/speaking.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/speaking.py
#  Used by   : warp2/train/finetune.py (around the cluster expansion inside a
#              training round).
#  Uses      : warp2/settings.py; stdlib threading, time.
#  Description:
#    A training child that is busy with long work that prints nothing says so,
#    once in a while, on its own output, so the parent's silence bound
#    (warp2/record/children.py run_watched, quiet_seconds) reads it as alive.
#  User intention (Andrew, 2026-09-11):
#    "we should take away the deadlines and have it more reactive ... and have
#    a master deadline way after that that will take care of when it runs off
#    the rails or freezes."
#    Found 2026-10-17 (BUILD_LOG 305): round 39, the first training round in
#    eight days, taught 5161 steps, hit a loss under 0.05, started the cluster
#    expansion over 6382 rows (it prints nothing) and was killed 300 s later
#    as "silent". Real work was read as a freeze. The master deadline still
#    bounds it.
# ============================================================================
from __future__ import annotations

import threading
import time

from warp2.settings import fraction

# How often a busy child says it is still working. Intention: well inside the
# parent's 300 s silence bound (runner.TRAIN_QUIET_SECONDS), cheap to print.
EVERY_SECONDS = fraction("WARP3_TRAIN_SPEAK_EVERY_SECONDS", 30.0, minimum=0.05)


class Speaking:
    """While a block of long work runs, print one "still working" line every so often.

    Intention: the smallest thing that keeps an honest long job from being
    read as silent. It says what the work is and how long it has run, so the
    child's output also shows where the time went.
    """

    def __init__(self, what: str, every: float = 0.0, say=None) -> None:
        """Intention: keep the name of the work, how often to speak, and where the line goes (print by default)."""
        self.what = str(what)
        self.every = float(every) if every and every > 0 else float(EVERY_SECONDS)
        self.say = say if say is not None else (lambda line: print(line, flush=True))
        self._done = threading.Event()
        self._thread: threading.Thread | None = None
        self.began = 0.0

    def line(self) -> str:
        """Intention: one plain line naming the work and its seconds so far."""
        return f"WARP3_TRAIN_BUSY what={self.what} seconds={time.monotonic() - self.began:.0f}"

    def _speak(self) -> None:
        """Intention: the thread body — speak every `every` seconds until told to stop."""
        while not self._done.wait(self.every):
            try:
                self.say(self.line())
            except Exception:
                # Intention: a closed output must not kill the work it watches.
                return

    def __enter__(self) -> "Speaking":
        """Intention: start the clock and the speaking thread."""
        self.began = time.monotonic()
        self._thread = threading.Thread(target=self._speak, name=f"speaking:{self.what}", daemon=True)
        self._thread.start()
        return self

    def __exit__(self, kind, value, tb) -> None:
        """Intention: stop speaking when the work ends, however it ends."""
        self._done.set()
        if self._thread is not None:
            self._thread.join(timeout=max(1.0, self.every))
