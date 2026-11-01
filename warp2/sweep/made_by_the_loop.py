# WARP2/warp2/sweep/made_by_the_loop.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/sweep/made_by_the_loop.py
#  Used by   : warp2/sweep/work_sweep.py.
#  Uses      : state/writes/writes/writes.jsonl (every write the loop made,
#              with the bytes it left); stdlib hashlib, json, pathlib.
#  Description:
#    The files whose bytes are exactly what the loop last wrote there. Only
#    these are ever swept: code a person wrote, or changed after the loop,
#    is never taken out — MEASURED 2026-09-24, the rules alone would have
#    archived projects/behemoth_eye/eye/warp_eye.py (the Eye itself) for one
#    deliberately empty method.
#  User intention (Andrew): only change what is asked; the sweep is for the
#    models' slop, not his work.
# ============================================================================
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def loop_made(root, state) -> set:
    """Intention: every path whose file on disk is byte for byte the loop's last write."""
    lane = Path(state) / "writes" / "writes" / "writes.jsonl"
    last: dict = {}
    try:
        with lane.open(encoding="utf-8") as rows:
            for line in rows:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if entry.get("stage") == "receipt" and entry.get("outcome") == "written" and entry.get("path"):
                    last[entry["path"]] = entry.get("after")
    except OSError:
        return set()
    out = set()
    for path, after in last.items():
        full = Path(root) / path
        try:
            if after and hashlib.sha256(full.read_bytes()).hexdigest() == after:
                out.add(path)
        except OSError:
            continue
    return out
