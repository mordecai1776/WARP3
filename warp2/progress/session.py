# WARP2/warp2/progress/session.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/progress/session.py
#  Used by   : warp2/progress/gather.py.
#  Uses      : warp2/progress/files.py; reads the end of
#              state/journals/continuous.jsonl (warp2/record/journal.py).
#  Description:
#    What this run of the warp has done since it opened: how many steps, how
#    many ended well, each error with the file that says where it broke, the
#    errors steps caught and stepped past (BUILD_LOG 295), and how long since
#    the last entry — a long silence while the runner beats is a long step,
#    a long silence while it does not is a stall.
#  User intention (Andrew, defect rule 7): no silent degradation; 2026-09-24:
#    "tests must show visual cues ... what failed, where it is stuck".
# ============================================================================
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

from warp2.progress import files

# Intention: how much of the journal's end is read — far more than one run writes.
TAIL_BYTES = 4_000_000
# Intention: the record's own bookkeeping, not steps of work.
_BOOKKEEPING = {"open_session", "seal_session", "unconfirmed_from_earlier_run"}


def _seconds(ts: str) -> float | None:
    """Intention: an ISO time as seconds since the epoch, None when it cannot be read."""
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _since_open(rows: list) -> list:
    """Intention: the entries after the newest open_session (all of them when there is none in reach)."""
    for at in range(len(rows) - 1, -1, -1):
        if rows[at].get("verb") == "open_session":
            return rows[at:]
    return rows


class ThisSession:
    """What the warp has done since it last opened."""

    def __init__(self, state, clock=time.time) -> None:
        """Intention: where the journal is, and the clock that ages its last entry."""
        self.path = Path(state) / "journals" / "continuous.jsonl"
        self.clock = clock

    def read(self) -> dict:
        """Intention: steps, errors with where they broke, stepped-past errors, and the silence since the last entry."""
        summary = dict(files.derived(self.path, "this_session", summarise) or summarise(self.path))
        last = summary.pop("last_seconds", None)
        summary["silent_seconds"] = None if last is None else max(0.0, self.clock() - last)
        return summary


def summarise(path) -> dict:
    """Intention: what the end of the journal says about this run — kept small, worked out only when the journal grows."""
    rows = _since_open(files.tail_rows(path, TAIL_BYTES))
    steps = [r for r in rows if r.get("verb") and r.get("verb") not in _BOOKKEEPING]
    errors = [{"at": str(r.get("ts") or ""), "step": str(r.get("verb")),
               "error": str(r.get("error") or "")[:300], "dump": str(r.get("dump") or "")}
              for r in steps if r.get("outcome") == "error"]
    stepped: dict = {}
    for r in steps:
        for where, times in dict(r.get("stepped_past") or {}).items():
            stepped[where] = stepped.get(where, 0) + int(times or 0)
    opened = rows[0] if rows and rows[0].get("verb") == "open_session" else {}
    last = _seconds(rows[-1].get("ts")) if rows else None
    return {"opened": str(opened.get("ts") or ""), "steps": len(steps),
            "ok": sum(1 for r in steps if r.get("outcome") == "ok"),
            "errors": errors[-20:], "error_count": len(errors),
            "stepped_past": dict(sorted(stepped.items(), key=lambda kv: -kv[1])[:20]),
            "last_seconds": last,
            "last_step": str((steps[-1] if steps else {}).get("verb") or "")}
