# WARP2/warp2/models/still_here.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/still_here.py
#  Used by   : warp2/models/inference.py (the child that asks one model).
#  Uses      : stdlib only (threading, time, urllib).
#  Description:
#    While a model is working, says "still here" on the child's output every
#    few seconds — but only while the thing doing the work is really there.
#    For an Ollama model that means Ollama's server still answers; for a model
#    run in this process it means the process is alive. The parent watches for
#    these lines and ends the child only when they stop.
#  User intention (Andrew):
#    2026-09-24: "there should not be a time out, just a check to make sure it
#    is still running." A slow answer is still an answer; only a model that has
#    stopped running is ended.
# ============================================================================
from __future__ import annotations

import sys
import threading
import time
import urllib.request
from warp2.record.swallowed import noted

# Intention: the line the parent sees grow. Anything short works; it is never
# read as part of the answer (the answer is the WARP2_ANSWER= line).
BEAT = "."


class StillHere:
    """A daemon thread that beats while `alive()` says yes.

    Intention: it does no work and holds nothing, so it cannot be the reason
    the model stops. If `alive()` says no, it simply stays quiet, and the
    parent's silence check does the rest.
    """

    def __init__(self, every: float, alive=None, out=None) -> None:
        """Intention: keep the beat interval (at least 0.05 s), the alive check and where beats are written."""
        self.every = max(0.05, float(every))
        self.alive = alive or (lambda: True)
        self.out = out or sys.stderr
        self._stop = threading.Event()

    def start(self) -> "StillHere":
        """Intention: start the beat thread in the background and return self."""
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def _run(self) -> None:
        """Intention: one beat per interval, and only when the worker is there."""
        while not self._stop.wait(self.every):
            try:
                if self.alive():
                    self.out.write(BEAT + "\n")
                    self.out.flush()
            except Exception as exc:
                noted("warp2/models/still_here.py:StillHere._run", exc)

    def stop(self) -> None:
        """Intention: tell the beat thread to stop."""
        self._stop.set()


def server_answers(chat_url: str, within: float):
    """A check that an Ollama server is still there, from its chat address.

    Intention: asks the cheapest thing Ollama has (/api/version). A server
    that is loading or writing still answers it; one that has died or hung
    does not, and then the beats stop.
    """
    base = chat_url.split("/api/")[0] if "/api/" in chat_url else chat_url.rstrip("/")

    def check() -> bool:
        """Intention: True when the server answers /api/version in time, so the beats can go on."""
        started = time.monotonic()
        try:
            with urllib.request.urlopen(base + "/api/version", timeout=max(0.5, float(within))):
                return time.monotonic() - started <= float(within) * 2
        except Exception:
            return False

    return check
