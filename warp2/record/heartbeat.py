# WARP3/warp2/record/heartbeat.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/heartbeat.py
#  Used by   : warp2/record/supervisor.py (the child beats, the parent reads).
#  Uses      : warp2/settings.py; stdlib os, tempfile, threading, time.
#  Description:
#    Whether a running body is still alive. The child touches a file from a
#    thread of its own; the parent reads when it was last touched. Nothing here
#    predicts how long anything should take.
#  User intention (Andrew, 2026-09-11):
#    "we should take away the deadlines and have it more reactive ... and have
#    a master deadline way after that that will take care of when it runs off
#    the rails or freezes."
#
#    The deadline was a PREDICTION — a verb's measured mean plus four spreads,
#    times three — and a prediction has to be set for the worst case and then
#    it cuts off the honest one. It killed training at 602 s with a complete
#    dataset twice in one run. A beat is not a prediction: a body still beating
#    is working, however long that takes, and one that has stopped beating is
#    frozen, however little time has passed. That is the difference between
#    reading the clock and reading the thing.
#
#    A FILE, NOT THE RESULT QUEUE. The queue carries the answer and is read
#    once; a beat has to be readable while the body is mid-work and must not be
#    able to fill anything up. A single file whose modification time moves is
#    the smallest thing that says "still here", and it costs one stat to read.
# ============================================================================
from __future__ import annotations

import os
import tempfile
import threading
import time
from pathlib import Path

from warp2.settings import fraction

# How often the child says it is still there. Short enough that a freeze is
# noticed while a person is still watching, long enough to be free.
BEAT_SECONDS = fraction("WARP3_HEARTBEAT_SECONDS", 2.0, minimum=0.05)

# How long a silence has to last before the body is called LATE — a notice, and
# the child has been dumping its own stack since it crossed this line, so there
# is something to read. Not a duration the work has to fit inside.
SILENT_SECONDS = fraction("WARP3_HEARTBEAT_SILENT_SECONDS", 120.0, minimum=1.0)

# How many silences past that before it is gone. Late is not the same as frozen:
# a body can miss a beat under load and come back.
GONE_MULTIPLE = fraction("WARP3_HEARTBEAT_GONE_MULTIPLE", 3.0, minimum=1.0)


def beat_path(where: Path, verb: str) -> Path:
    """Where one running body leaves its beat.

    Intention: named for the verb and the process, so two bodies of the same
    verb never read each other's beat — which would make a frozen one look
    alive for exactly as long as the other kept working.
    """
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in str(verb))[:60]
    return Path(where) / f"beat_{safe}_{os.getpid()}_{time.time_ns()}"


class Beating:
    """The child's end: say "still here" until the work is done.

    Intention: a daemon thread and one timestamp. It does no work, reads
    nothing and decides nothing — if it did, a fault in it could stop the body
    it exists to watch.
    """

    def __init__(self, path: Path, every: float = 0.0) -> None:
        """Intention: set the beat file and how often to beat; nothing runs until start."""
        self.path = Path(path)
        self.every = float(every or BEAT_SECONDS)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> "Beating":
        """Intention: beat once now, then keep beating on a background thread."""
        self.touch()
        self._thread = threading.Thread(target=self._beat, daemon=True)
        self._thread.start()
        return self

    def touch(self) -> None:
        """Intention: write one beat to the file; a failed write is skipped, the next beat tries again."""
        # Intention: the write is atomic-ish and tiny on purpose. A beat that
        # can half-write is a beat that can be misread as a freeze.
        try:
            self.path.write_bytes(b"1")
        except OSError:
            pass

    def _beat(self) -> None:
        """Intention: the background loop: beat every `every` seconds until stopped."""
        while not self._stop.wait(self.every):
            self.touch()

    def stop(self) -> None:
        """Intention: tell the background loop to stop beating."""
        self._stop.set()

    def __enter__(self) -> "Beating":
        """Intention: start beating when a with-block begins."""
        return self.start()

    def __exit__(self, kind, value, tb) -> None:
        """Intention: stop beating when the with-block ends, however it ends."""
        self.stop()


class Watching:
    """The parent's end: when did it last say anything, and is that too long ago.

    Intention: ONE READING, ASKED TWO WAYS. `late` is worth a notice and a
    stack; `gone` is worth cancelling. Both are about SILENCE, so neither can
    be made wrong by work that legitimately takes a long time.
    """

    def __init__(self, path: Path, silent: float = 0.0, gone_multiple: float = 0.0,
                 grace: float = 0.0) -> None:
        """Intention: set the beat file to watch, how long silence is allowed, when it counts as gone, and the
        start-up grace."""
        self.path = Path(path)
        self.silent = float(silent or SILENT_SECONDS)
        self.gone_at = self.silent * float(gone_multiple or GONE_MULTIPLE)
        # Intention: before its first beat the body has not started yet — on
        # Windows a spawned child is still importing. That wait is the cost of
        # starting on this machine, measured by the caller, not a freeze.
        self.grace = max(0.0, float(grace))
        self.started = time.monotonic()
        self._last_seen = 0.0
        self._heard_at = self.started

    def quiet_for(self) -> float:
        """Seconds since the body last said it was there.

        Intention: measured from OUR clock at the moment the beat CHANGED, not
        from the file's own timestamp — a clock that jumps, a filesystem with a
        coarse timestamp, or a tree on a synced drive would all otherwise make
        a working body look frozen.
        """
        try:
            seen = self.path.stat().st_mtime_ns
        except OSError:
            seen = self._last_seen
        if seen != self._last_seen:
            self._last_seen = seen
            self._heard_at = time.monotonic()
        return time.monotonic() - self._heard_at

    def heard(self) -> bool:
        """Intention: has the body said anything at all yet."""
        self.quiet_for()
        return self._last_seen != 0.0

    def _before_first(self) -> float:
        """Intention: the start-up grace, only while nothing has been heard."""
        return 0.0 if self.heard() else self.grace

    def late(self) -> bool:
        """Intention: has the body been quiet longer than the allowed silence."""
        return self.quiet_for() >= self.silent + self._before_first()

    def gone(self) -> bool:
        """Intention: has the body been quiet long enough to be treated as frozen and ended."""
        return self.quiet_for() >= self.gone_at + self._before_first()

    def says(self) -> str:
        """Intention: a plain sentence of how long the body has been quiet, for notices and reports."""
        return (f"it stopped saying it was there {self.quiet_for():.1f}s ago "
                f"(silence is allowed for {self.gone_at:.1f}s)")

    def forget(self) -> None:
        """Intention: leave nothing behind. A beat file that outlives its body
        is a file somebody will one day read as a live one."""
        try:
            self.path.unlink()
        except OSError:
            pass


def scratch() -> Path:
    """Where beats live when nobody said.

    Intention: volatile by nature — a beat means nothing once the process that
    wrote it is gone, so it belongs with the other things that do not survive a
    restart, never in the synced tree.
    """
    from warp2.record.stop import runtime_dir
    try:
        where = Path(runtime_dir()) / "beats"
        where.mkdir(parents=True, exist_ok=True)
        return where
    except OSError:
        return Path(tempfile.gettempdir())
