# WARP2/warp2/models/patience.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/patience.py
#  Used by   : warp2/models/roster.py (hands one to each model it enlists),
#              warp2/models/backends.py `command_model` (asks it how long to
#              wait, and tells it how the wait ended).
#  Uses      : warp2/record/heartbeat.py (SILENT_SECONDS, the starting
#              silence), warp2/record/supervisor.py (MASTER_SECONDS, the
#              starting whole bound), warp2/util.py (atomic write),
#              warp2/record/locks.py (one writer at a time across processes); stdlib json.
#  Description:
#    How long to wait on each model, learned. A model is never ended for
#    being slow — only for going silent (its "still here" lines stop) or for
#    passing the far outer bound. Each time a model is ended one of those
#    ways, the wait it gets next time doubles. When it answers, the wait that
#    worked is kept. Kept in state/models/patience.json so it survives a
#    restart.
#  User intention (Andrew):
#    2026-09-24: "there should not be a time out, just a check to make sure it
#    is still running — and if there really has to be one make it adaptive, so
#    if everything fails then it tries again with more and more time until
#    something does not fail."
# ============================================================================
from __future__ import annotations

import json
import threading
from pathlib import Path

from warp2.settings import fraction

# Intention: how much more room each miss earns. Doubling reaches any real
# need in a few tries and never needs a ceiling written down.
GROWTH = 2.0

# Intention: learning patience, never machine-sized. The adaptive record can
# keep growing, but no single model call may hold the live loop for hours.
MAX_CALL_SECONDS = fraction("WARP2_MODEL_MAX_CALL_SECONDS", 600.0, minimum=30.0)
MAX_SILENCE_SECONDS = fraction("WARP2_MODEL_MAX_SILENCE_SECONDS", 300.0, minimum=10.0)


class Patience:
    """Per model: how long silence may last, and how long the whole call may."""

    def __init__(self, path: Path | None = None) -> None:
        """Intention: keep the file the per-model limits live in and load them."""
        self.path = Path(path) if path else None
        self._lock = threading.Lock()
        self._rows = self._read()

    def _read(self) -> dict:
        """Intention: what was learned before; nothing yet is an empty book."""
        if self.path is None or not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write(self) -> None:
        """Intention: saved whole and at once, so a crash never leaves half a book."""
        if self.path is None:
            return
        from warp2.util import atomic_write_bytes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.path, json.dumps(self._rows, indent=1, sort_keys=True).encode("utf-8"))

    def _row(self, name: str) -> dict:
        """Intention: a model never seen starts at the machine's own bounds."""
        from warp2.record.heartbeat import SILENT_SECONDS
        from warp2.record.supervisor import MASTER_SECONDS
        return self._rows.setdefault(str(name), {"silence": float(SILENT_SECONDS),
                                                 "whole": float(MASTER_SECONDS),
                                                 "missed": 0, "answered": 0})

    def silence(self, name: str) -> float:
        """How long this model may say nothing before it is taken as stopped."""
        with self._lock:
            return float(self._now(name)["silence"])

    def whole(self, name: str) -> float:
        """The far outer bound for one call to this model."""
        with self._lock:
            return float(self._now(name)["whole"])

    def _now(self, name: str) -> dict:
        """Intention: the row as it is on disk now, so what another process learned is used here too (check G1)."""
        if self.path is not None:
            self._rows = self._read()
        return self._row(name)

    def call_budget(self, name: str) -> float:
        """The learned patience, bounded so one live pass can recover."""
        return min(self.whole(name), float(MAX_CALL_SECONDS))

    def silence_budget(self, name: str) -> float:
        """The learned silence allowance, bounded independently of call time."""
        return min(self.silence(name), float(MAX_SILENCE_SECONDS))

    def went_silent(self, name: str) -> None:
        """Intention: it was ended for silence, so next time it gets twice the room."""
        self._change(name, lambda row: row.update(silence=float(row["silence"]) * GROWTH,
                                                  missed=int(row["missed"]) + 1))

    def ran_out(self, name: str) -> None:
        """Intention: it passed the whole bound while still working — double that."""
        self._change(name, lambda row: row.update(whole=float(row["whole"]) * GROWTH,
                                                  missed=int(row["missed"]) + 1))

    def answered(self, name: str) -> None:
        """Intention: the room that worked is kept; only the count moves."""
        self._change(name, lambda row: row.update(answered=int(row["answered"]) + 1))

    def _change(self, name: str, change) -> None:
        """One model's row changed on what is on disk NOW, then written.

        Intention (2026-10-09, check G1): ONE BOOK, MANY WRITERS. The runner
        and the web lane each loaded this file once and later wrote their
        whole copy back, so one wiped out what the other had learned. Every
        change now re-reads the file under a lock shared by every process,
        changes only its own row, and writes the result.
        """
        with self._lock:
            if self.path is None:
                change(self._row(name))
                return
            from warp2.record.locks import Lock
            with Lock(self.path, seconds=60):
                self._rows = self._read()
                change(self._row(name))
                self._write()
