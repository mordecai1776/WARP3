# WARP2/warp2/models/legacy.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/legacy.py
#  Used by   : warp2/models/roster.py (legacy_seats: offered in `models find`).
#  Uses      : (stdlib) pathlib, os, typing; warp2.util.
#  Description:
#    Legacy seats: base or restored models standing in for tasks that have no
#    proven specialist yet. Legacy routes work in human-readable hydrated forms
#    and are always explicit — never pretending a legacy model is a specialist.
#  User intention (Andrew 2026-07-20):
#    "See if we can get the old models back in there or put new legacy models
#    for every task in case there is no trained dehydrated token model for a
#    task."
# ============================================================================
from __future__ import annotations

from pathlib import Path
from typing import Any

_WEIGHT_GLOBS = ("*.safetensors", "*.gguf", "*.bin", "*.pt")


def _has_weights(d: Path) -> bool:
    """True if directory holds real weight files."""
    return d.is_dir() and any(any(d.glob(g)) for g in _WEIGHT_GLOBS)


def discover_legacy_models(warp_root: str | Path) -> list[dict[str, Any]]:
    """Discover real weight directories available to serve as legacy fallback seats."""
    root = Path(warp_root)
    homes = [
        ("model_home", root / "models"),
        ("vault_restore", root / "models_restore"),
        ("drop_in", root / "drop_in_models"),
    ]
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for source, home in homes:
        if not home.is_dir():
            continue
        for d in sorted(home.iterdir()):
            if not _has_weights(d) or d.name in seen:
                continue
            seen.add(d.name)
            found.append({
                "model_id": d.name,
                "source": source,
                "path": str(d),
                "hydrated_capable": True,
                "is_specialist": False,
            })
    return found
