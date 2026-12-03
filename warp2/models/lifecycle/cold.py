# WARP3/warp2/models/lifecycle/cold.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/lifecycle/cold.py
#  Used by   : warp2/models/lifecycle/{tend,pull}.py.
#  Uses      : warp2/record/stop.py (runtime_dir — off OneDrive), warp2/util.py;
#              stdlib gzip, json, shutil, pathlib.
#  Description:
#    Where retired models go: their weights compressed, their scores kept for
#    good. When space is needed, the lowest-scoring weights are cleared first;
#    their scores stay.
#  User intention (Andrew, 2026-09-23): "Compress the file and keep the scores
#    and have it get rid of the worst of those when it needs space".
# ============================================================================
from __future__ import annotations

import gzip
import json
import shutil
from pathlib import Path

from warp2.util import now_iso

BLOCK = 8 * 1024 * 1024


def cold_home() -> Path:
    """Intention: in the machine's own runtime folder, never the synced tree — model files corrupt on OneDrive."""
    from warp2.record.stop import runtime_dir
    return runtime_dir() / "cold_models"


class ColdStore:
    """Retired models: compressed weights, and scores that are never thrown away."""

    def __init__(self, home: Path | None = None) -> None:
        """Intention: keep the cold-store folder and its index file."""
        self.home = Path(home) if home else cold_home()
        self.index = self.home / "index.json"

    def _read(self) -> dict:
        """Intention: read the cold-store index; a missing or broken file reads as empty."""
        try:
            return json.loads(self.index.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _write(self, rows: dict) -> None:
        """Intention: write the cold-store index whole through a temp file, so it is never half written."""
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.index.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, indent=1), encoding="utf-8")
        tmp.replace(self.index)

    @staticmethod
    def score_of(scores: dict) -> float:
        """Intention: one number to rank retired models by — their best measured performance."""
        values = [float(v.get("performance") or 0) for v in (scores or {}).values() if isinstance(v, dict)]
        return max(values) if values else 0.0

    def keep(self, name: str, weights: str, scores: dict, entry: dict) -> dict:
        """Compress the weights file into the cold store and write the scores down.

        Intention: THE SCORES FIRST. They are small and they are what matters
        later; the compressed weights are what can be let go.
        """
        rows = self._read()
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in str(name))
        target = self.home / f"{safe}.gguf.gz"
        rows[str(name)] = {"scores": scores, "score": self.score_of(scores), "entry": entry,
                           "retired_at": now_iso(), "file": "", "bytes": 0}
        self._write(rows)
        if weights and Path(weights).is_file():
            self.home.mkdir(parents=True, exist_ok=True)
            with open(weights, "rb") as source, gzip.open(target, "wb", compresslevel=1) as sink:
                shutil.copyfileobj(source, sink, BLOCK)
            rows[str(name)].update(file=str(target), bytes=target.stat().st_size,
                                   original_bytes=Path(weights).stat().st_size)
            self._write(rows)
        return rows[str(name)]

    def make_room(self, needed: int, free_now: int) -> list:
        """Clear the lowest-scoring compressed weights until `needed` bytes are free. Scores stay."""
        cleared = []
        rows = self._read()
        for name, row in sorted(rows.items(), key=lambda kv: kv[1].get("score", 0.0)):
            if free_now >= int(needed):
                break
            path = Path(row.get("file") or "")
            if not row.get("file") or not path.is_file():
                continue
            size = path.stat().st_size
            path.unlink()
            free_now += size
            row.update(file="", bytes=0, cleared_at=now_iso(), cleared_because="space was needed")
            cleared.append(name)
        if cleared:
            self._write(rows)
        return cleared

    def names(self) -> set:
        """Intention: every model ever retired, so the scout never pulls one back unasked."""
        return set(self._read())
