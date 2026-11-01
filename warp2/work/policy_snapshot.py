# WARP2/warp2/work/policy_snapshot.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/policy_snapshot.py
#  Used by   : warp2/work/ (policy snapshots)
#  Uses      : stdlib only, warp2/util.py.
#  Description:
#    Atomic snapshots for adaptive policy state.
#  User intention (Andrew):
#    Snapshot and restore policy, roster, and weights atomically together.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from warp2.util import atomic_write_bytes, canonical, now_iso


def save(path: str | Path, *, gains: dict[str, Any], budgets: dict[str, Any], roster: dict[str, Any] | None = None) -> dict[str, Any]:
    """Intention: atomical save of policy state, gains, and roster together."""
    payload = {"saved_at": now_iso(), "gains": gains, "budgets": budgets, "roster": roster or {}}
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(target, canonical(payload).encode("utf-8"))
    return payload


def load(path: str | Path) -> dict[str, Any]:
    """Intention: restore snapshot payload or empty dict on failure."""
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}
