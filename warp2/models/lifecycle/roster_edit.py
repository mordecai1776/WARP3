# WARP2/warp2/models/lifecycle/roster_edit.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/lifecycle/roster_edit.py
#  Used by   : warp2/models/lifecycle/tend.py.
#  Uses      : warp2/models/roster.py (ROSTER — the file's name), warp2/util.py.
#  Description:
#    The two changes the fleet's life makes to models.json: add a model to try,
#    and retire one — never delete an entry, so what was tried stays written.
#  User intention (Andrew): which models exist lives in a file he can read and
#    edit, not in code.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.util import now_iso

# Intention: what a new model is tried on — everything the text models do.
EVERY_KIND = ["build", "test", "revise", "connect", "practice"]


class RosterEdit:
    """models.json, read and written whole."""

    def __init__(self, root) -> None:
        """Intention: keep the path of the roster file under the root."""
        from warp2.models.roster import ROSTER
        self.path = Path(root) / ROSTER

    def read(self) -> dict:
        """Intention: no models.json yet is an empty roster, not a crash."""
        if not self.path.is_file():
            return {"models": []}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, data: dict) -> None:
        """Intention: write the whole roster to a temp file and move it into place, so it is never half written."""
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def entries(self) -> list:
        """Intention: the model rows, whichever shape the file is in."""
        data = self.read()
        return data["models"] if isinstance(data, dict) else data

    def add(self, name: str, url: str, found: dict) -> dict:
        """Add a model to try, on every kind of work, marked as a candidate."""
        data = self.read()
        rows = data["models"] if isinstance(data, dict) else data
        if any(str(r.get("name")) == str(name) for r in rows):
            return {}
        entry = {"name": str(name), "how": "ollama", "path": str(url), "role": "candidate",
                 "kinds": list(EVERY_KIND), "seconds": 60, "max_tokens": 2048,
                 "context_budget": 8192, "trainable": False, "enabled": True,
                 "note": f"found by the scout {now_iso()[:10]}: {found.get('term')} search, "
                         f"{found.get('downloads')} downloads, {found.get('bytes')} bytes"}
        rows.append(entry)
        self._write(data)
        return entry

    def retire(self, name: str, why: str) -> dict:
        """Turn a model off, with the reason. The row stays, so it can be read or turned back on."""
        data = self.read()
        rows = data["models"] if isinstance(data, dict) else data
        for row in rows:
            if str(row.get("name")) == str(name):
                row.update(enabled=False, disabled_reason=str(why), retired_at=now_iso())
                self._write(data)
                return dict(row)
        return {}

    def graduate(self, name: str) -> None:
        """Intention: a candidate that proved itself stops being called a candidate."""
        data = self.read()
        rows = data["models"] if isinstance(data, dict) else data
        for row in rows:
            if str(row.get("name")) == str(name) and row.get("role") == "candidate":
                row["role"] = "worker"
                row["note"] = str(row.get("note") or "") + f"; kept {now_iso()[:10]}"
                self._write(data)
