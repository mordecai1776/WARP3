# WARP2/warp2/models/lifecycle/pull.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/lifecycle/pull.py
#  Used by   : warp2/models/lifecycle/tend.py, which starts it as its own
#              process and reads what it writes.
#  Uses      : warp2/models/lifecycle/{ollama,cold}.py; stdlib json, sys.
#  Description:
#    The slow half of the fleet's life, in a process of its own so the loop
#    never waits on it: pulling a new model (gigabytes), or retiring one
#    (compress its weights into the cold store, then delete it from Ollama).
#    Every step is a line in its status file; the last line says how it ended.
#  User intention (Andrew, 2026-09-12): the machine's own work is split up, so
#    it never holds the whole loop — "just not if it is on its own work".
# ============================================================================
from __future__ import annotations

import json
import sys
import time
from pathlib import Path


def _line(status_file: Path, **row) -> None:
    """Intention: one flushed line per step, so the parent can read how far it got."""
    row["at"] = time.time()
    with open(status_file, "a", encoding="utf-8") as out:
        out.write(json.dumps(row, default=str) + "\n")


def pull(base: str, name: str, status: Path) -> dict:
    """Pull one model into Ollama."""
    from warp2.models.lifecycle.ollama import Ollama
    seen = {"last": 0.0}

    def say(row):
        """Intention: write a pull progress line, at most every five seconds and always on success."""
        # Intention: a progress line at most every few seconds, not per chunk.
        if time.time() - seen["last"] > 5 or row.get("status") == "success":
            seen["last"] = time.time()
            _line(status, step="pull", status=row.get("status"), completed=row.get("completed"),
                  total=row.get("total"))
    last = Ollama(base).pull(name, say)
    ok = str(last.get("status") or "") == "success"
    return {"ended": "pulled" if ok else "failed", "said": last.get("status") or last.get("error") or ""}


def retire(base: str, name: str, status: Path, scores: dict, entry: dict) -> dict:
    """Keep a retired model cold, then remove it from Ollama.

    Intention: DELETE ONLY AFTER THE COLD COPY IS WRITTEN. If compressing
    fails the model stays in Ollama, turned off in the roster — nothing is
    lost to a half-finished retirement.
    """
    from warp2.models.lifecycle.cold import ColdStore
    from warp2.models.lifecycle.ollama import Ollama
    server = Ollama(base)
    weights = server.weights_file(name)
    _line(status, step="compress", weights=weights)
    kept = ColdStore().keep(name, weights, scores, entry)
    if weights and not kept.get("file"):
        return {"ended": "failed", "said": "the cold copy was not written; left in Ollama"}
    server.delete(name)
    return {"ended": "retired", "said": f"kept {kept.get('bytes', 0)} bytes cold", "cold": kept.get("file", "")}


def main(argv=None) -> int:
    """Intention: argv is one JSON job, so nothing has to be escaped for a shell."""
    job = json.loads((sys.argv[1:] if argv is None else argv)[0])
    status = Path(job["status"])
    status.parent.mkdir(parents=True, exist_ok=True)
    try:
        if job["do"] == "pull":
            ended = pull(job["base"], job["name"], status)
        else:
            ended = retire(job["base"], job["name"], status, job.get("scores") or {}, job.get("entry") or {})
    except Exception as exc:
        ended = {"ended": "failed", "said": f"{type(exc).__name__}: {exc}"}
    _line(status, done=True, **ended)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
