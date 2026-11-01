# WARP2/warp2/ui/runner.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/runner.py
#  Used by   : warp2/ask/window.py and warp2/ui/observer.py (the Action Centre
#              and cockpit Run/Resume controls call `start`).
#  Uses      : subprocess, pathlib; warp2/record/stop.py (Halt, runtime_dir),
#              warp2/record/locks.py (Lock, Held), warp2/record/bytecode.py
#              (honest_cache), warp2/ui/restarts.py (CrashPause, ExitNote),
#              warp2/control/preflight.py (the prestart gate), warp2/ask/thread.py.
#  Description:
#    Starts the real runner and keeps it running: a clean reload (exit 3)
#    restarts it at once, and a crash (any other non-zero exit) restarts it
#    after a pause that grows only while the crash keeps coming back quickly.
#    Exit 0 is an ending on purpose and ends this too, as before.
#  User intention (Andrew):
#    The GUI controls must be wired to the working system.
#    2026-09-23: "fix why it didnt restart itself." It stopped for good on
#    any exit code but 3, so one crash inside `train_chat` left the warp down.
# ============================================================================

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from warp2.record.stop import Halt, runtime_dir
from warp2.record.locks import Held, Lock
from warp2.ui.restarts import CrashPause, ExitNote


def start(root: Path, state: Path) -> dict[str, any]:
    """Request a runner; its workspace ownership lock prevents duplicate work."""
    root, state = Path(root).resolve(), Path(state).resolve()
    log = runtime_dir() / "gui-runner.log"
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with log.open("ab") as output:
        process = subprocess.Popen(
            [sys.executable, "-B", "-m", "warp2.ui.runner", str(root), str(state)],
            cwd=root, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
            creationflags=flags,
        )
    return {"status": "runner requested", "pid": process.pid, "log": str(log)}


def wait_unless_halted(state: Path, seconds: float) -> bool:
    """Sleep up to `seconds`, a second at a time. True if ALL_STOP was raised meanwhile.

    Intention: a long pause after repeated crashes must never delay a stop.
    """
    ends = time.monotonic() + max(0.0, float(seconds))
    while time.monotonic() < ends:
        if Halt(state).raised():
            return True
        time.sleep(min(1.0, max(0.0, ends - time.monotonic())))
    return Halt(state).raised()


def main(argv: list[str] | None = None) -> int:
    """Keep the runner going through reloads and crashes until it ends on purpose.

    Intention: THE CRASH IS NOT THE ANSWER TO "SHOULD IT RUN". Before, any
    exit but a clean reload was returned as this process's own exit, and
    nothing started the loop again. Now a crash is written down, Andrew is
    told, and the loop comes back after a pause from warp2/ui/restarts.py.
    The next sitting's pathway then reports the step it died in, and the
    side-step streaks space that step out (warp2/work/side/failures.py).
    """
    from warp2.record.bytecode import honest_cache
    from warp2.ui.restarts import CrashPause, ExitNote

    root, state = map(Path, sys.argv[1:] if argv is None else argv)
    # Intention (2026-10-09, check F5): the window's Start runs the same
    # prestart regression gate WARP2.bat runs; a failed gate starts nothing
    # and says so where the crash notes go (warp2/control/preflight.py).
    from warp2.control.preflight import passes
    if not passes(root):
        try:
            from warp2.ask.thread import Thread, WARP
            Thread(state).add(WARP, "The warp was not started: the prestart regression tests failed. "
                                    "See state/diagnostics/tests.out.txt.", system=True)
        except Exception as exc:  # the refusal stands even when it cannot be said
            print(f"prestart regression failed; could not say so in the thread: {exc!r}", file=sys.stderr)
        return 1
    pause = CrashPause()
    note = ExitNote(state)
    # Serialise launch requests while the real runner owns its separate lock.
    try:
        with Lock(state.resolve() / "gui-runner", seconds=0):
            while not Halt(state).raised():
                began = time.monotonic()
                with honest_cache({**os.environ, "PYTHONUTF8": "1"}) as env:
                    result = subprocess.run(
                        [sys.executable, "-B", "-m", "warp2.run", "go", "--continuous",
                         "--root", str(root), "--state", str(state)],
                        cwd=root, env=env, stdin=subprocess.DEVNULL,
                    )
                lived = time.monotonic() - began
                # Intention: 0 IS AN ENDING ON PURPOSE — ALL_STOP, or another
                # runner already owns the workspace (warp2/run.py `go`). That
                # stays what it always was: this process ends too.
                if result.returncode == 0:
                    return 0
                wait = pause.after(result.returncode, lived)
                if not wait:
                    continue
                if Halt(state).raised():
                    break
                note.write(result.returncode, lived, wait)
                if wait_unless_halted(state, wait):
                    break
    except Held:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
