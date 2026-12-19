# WARP3/warp2/models/lifecycle/pull.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/lifecycle/pull.py
#  Used by   : warp2/models/lifecycle/tend.py, which starts it as its own
#              process and reads what it writes.
#  Uses      : warp2/models/lifecycle/{ollama,cold}.py;
#              warp2/house/fetch_model.py and warp2/house/held_small/door.py
#              (a house fetch and its small form); stdlib json, sys.
#  Description:
#    The slow half of the fleet's life, in a process of its own so the loop
#    never waits on it: pulling a new model (gigabytes), fetching one into the
#    house itself and keeping it small, or retiring one (compress its weights
#    into the cold store, then delete it from Ollama).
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


def fetch_house(repo: str, name: str, folder: str, taken, status: Path, state) -> dict:
    """Intention: one model fetched into the house's own store and kept in its small form, each step said as it
    goes. Nothing is enlisted here - the roster is written by the parent once this ends "fetched", so a half
    download never becomes a model the fleet tries. A model whose weights arrive but whose small form fails is
    still fetched: the house reads the weight files when the small form is missing, and says so."""
    from pathlib import Path as _Path
    from warp2.house.fetch_model import Refused, fetch as fetch_weights
    into = _Path(folder)
    _line(status, step="fetch", repo=repo, into=str(into), taken=list(taken or []))
    try:
        record = fetch_weights(repo, into, taken=list(taken or []) or None)
    except Refused as why:
        return {"ended": "refused", "said": str(why)}
    got = [f for f in into.rglob("*") if f.is_file()]
    whole = sum(f.stat().st_size for f in got)
    _line(status, step="fetched", files=len(got), bytes=whole, licence=record.get("licence"))
    if not any(f.suffix == ".safetensors" or f.suffix == ".bin" for f in got):
        return {"ended": "failed", "said": f"no weight files came with {repo} (asked for {record.get('taken')})"}
    kept = {"kept": 0, "bytes": 0}
    try:
        from warp2.house.held_small.door import WEIGHTS, door_of, small_home
        door = door_of(small_home(_Path(state)))
        for file in sorted(f for f in into.rglob(WEIGHTS) if f.is_file()):
            if door.fresh(into, file):
                continue
            door.keep(into, file)
            kept["kept"] += 1
            kept["bytes"] += file.stat().st_size
            _line(status, step="keep_small", file=file.name, kept=kept["kept"], bytes=kept["bytes"])
    except Exception as exc:  # noqa: BLE001
        # Intention: the weight files are the saved copy; a small form that fails is said, not hidden, and the
        # model is still fetched (the house reads the files when the small form is missing).
        _line(status, step="keep_small", failed=f"{type(exc).__name__}: {exc}")
    return {"ended": "fetched", "said": f"{len(got)} files, {whole} bytes, {kept['kept']} kept small",
            "bytes": whole, "name": name}


def main(argv=None) -> int:
    """Intention: argv is one JSON job, so nothing has to be escaped for a shell."""
    job = json.loads((sys.argv[1:] if argv is None else argv)[0])
    status = Path(job["status"])
    status.parent.mkdir(parents=True, exist_ok=True)
    try:
        if job["do"] == "pull":
            ended = pull(job["base"], job["name"], status)
        elif job["do"] == "fetch_house":
            # Intention: the state folder comes from the job (tend puts its own there); a default of "state"
            # would keep the small form wherever the child happened to be started (2026-12-18).
            ended = fetch_house(job["repo"], job["name"], job["folder"], job.get("taken") or [], status,
                                state=job["state"])
        else:
            ended = retire(job["base"], job["name"], status, job.get("scores") or {}, job.get("entry") or {})
    except Exception as exc:
        ended = {"ended": "failed", "said": f"{type(exc).__name__}: {exc}"}
    _line(status, done=True, **ended)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
