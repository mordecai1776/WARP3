# WARP3/warp2/sweep/seen.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/sweep/seen.py
#  Used by   : warp2/sweep/{work_sweep,kg_sweep}.py.
#  Uses      : warp2/util.py (sha256_hex, atomic_write_bytes); stdlib json.
#  Description:
#    What the sweep has already looked at, by what it looked like then: a file
#    by its bytes, a concept by its facts. The same thing is not judged twice;
#    anything that changes is looked at again.
#  User intention (Andrew): clean — nothing done over for nothing.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path


class Seen:
    """Things looked at, and what they looked like."""

    def __init__(self, state_dir, name: str) -> None:
        """Intention: state/sweep/<name>.json."""
        self.path = Path(state_dir) / "sweep" / f"{name}.json"
        try:
            self.rows = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.rows = {}

    def fresh(self, key: str, looks: str) -> bool:
        """Intention: not looked at yet as it looks now."""
        return self.rows.get(str(key), {}).get("looks") != looks

    def looked(self, key: str, looks: str, said: str) -> None:
        """Intention: looked at, as it looks now, and what was found."""
        self.rows[str(key)] = {"looks": looks, "said": said}

    def save(self) -> None:
        """Intention: written whole."""
        from warp2.util import atomic_write_bytes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.path, json.dumps(self.rows, indent=1, sort_keys=True).encode("utf-8"))


def looks_of(text: str) -> str:
    """Intention: what something looks like, as a short fingerprint."""
    from warp2.util import sha256_hex
    return sha256_hex(str(text).encode("utf-8"))[:16]
