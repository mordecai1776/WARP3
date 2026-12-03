# WARP3/warp2/ui/restarts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/restarts.py
#  Used by   : warp2/ui/runner.py (main — after every runner exit that was not
#              a clean reload).
#  Uses      : warp2/settings.py (fraction), warp2/util.py (now_iso),
#              warp2/ask/thread.py (telling Andrew).
#  Description:
#    What the runner does when the loop dies: how long it waits before it
#    starts it again, a line in state/diagnostics/runner_exits.jsonl saying
#    how it ended, and a plain sentence in the Action Centre.
#  User intention (Andrew, 2026-09-23):
#    "fix why it didnt restart itself." The runner only restarted on exit
#    code 3, the clean reload. The loop died inside `train_chat` at 05:22 and
#    the runner took the crash's exit code as a reason to stop for good.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.settings import fraction
from warp2.util import now_iso
from warp2.record.swallowed import noted

# Intention: how many times its own pause a run must last to count as having
# really run. A run that dies sooner than this is the same crash coming back,
# and the pause doubles. A run that lasts longer earns a fresh start.
PATIENCE = fraction("WARP3_RESTART_PATIENCE", 60.0, minimum=1.0)

# Intention: the first pause, in seconds — what the launcher's own loop waits.
FIRST_PAUSE = fraction("WARP3_RESTART_FIRST_PAUSE", 1.0, minimum=0.1)

CLEAN_RELOAD = 3


class CrashPause:
    """How long to wait before starting a runner that just died.

    Intention: DOUBLING, AND FORGIVING. A loop that dies once after an hour of
    work comes back in a second. A loop that dies again and again straight
    after it starts would otherwise spin the machine, so each quick death
    doubles the wait. One run that lasts earns the short pause back. There is
    no ceiling: the growth itself is the limit, and ALL_STOP ends it.
    """

    def __init__(self) -> None:
        """Intention: start at the first (short) pause; it grows only after quick deaths."""
        self.pause = float(FIRST_PAUSE)

    def after(self, returncode: int, lived: float) -> float:
        """The pause before the next start, given how the last run ended."""
        if int(returncode) == CLEAN_RELOAD:
            self.pause = float(FIRST_PAUSE)
            return 0.0
        if float(lived) >= self.pause * float(PATIENCE):
            self.pause = float(FIRST_PAUSE)
        else:
            self.pause = self.pause * 2.0
        return self.pause


class ExitNote:
    """Writes down how a runner ended, and tells Andrew.

    Intention: a crash left nothing a person could see. The pathway only
    learns about it at the next start, and there was no next start.
    """

    NAME = "runner_exits.jsonl"

    def __init__(self, state) -> None:
        """Intention: keep the state folder and the diagnostics file the exit rows go into."""
        self.state = Path(state)
        self.path = self.state / "diagnostics" / self.NAME

    def write(self, returncode: int, lived: float, pause: float) -> dict:
        """Intention: never the thing that stops the restart. A failed write is skipped."""
        row = {"at": now_iso(), "returncode": int(returncode),
               "lived_seconds": round(float(lived), 1), "restart_in": round(float(pause), 1)}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
        except OSError:
            pass
        self._tell(row)
        return row

    def _tell(self, row: dict) -> None:
        """Intention: in plain words, in the Action Centre."""
        minutes = row["lived_seconds"] / 60.0
        said = (f"The warp stopped with code {row['returncode']} after {minutes:.1f} min. "
                f"Starting it again in {row['restart_in']:.0f} s.")
        try:
            from warp2.ask.thread import Thread, WARP
            Thread(self.state).add(WARP, said, system=True, grounds=f"runner exit {row['at'][:19]}")
        except Exception as exc:
            noted("warp2/ui/restarts.py:ExitNote._tell", exc)
