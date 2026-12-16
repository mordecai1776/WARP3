# WARP3/warp2/progress/vault_remakes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/vault_remakes.py
#  Used by   : warp2/progress/health.py (the health card down the right).
#  Uses      : reads state/vault/mined/broken/ (warp2/vault/mined/small.py
#              moves a broken look-up there, BUILD_LOG 3001).
#  Description:
#    How many vault look-ups have been found broken, set aside and made again
#    from their record, and when the last one was. Zero reads as zero; only
#    a missing vault reads as not measured. Read only.
#  User intention (Andrew's protocol, BUILD_LOG 3002; Muse 3845): a part that
#    can go wrong with no sign gets a count on a face Andrew reads, so a
#    second time cannot be missed.
# ============================================================================
from __future__ import annotations

import time
from pathlib import Path

# Intention: the start of a set-aside look-up's name, the same "look-" the vault names its look-ups by.
LOOK_PREFIX = "look-"


def vault_remakes(state) -> dict | None:
    """Intention: {"count", "last"} for the look-ups kept in broken/; None when there is no vault to measure."""
    mined = Path(state) / "vault" / "mined"
    if not mined.is_dir():
        return None
    broken = mined / "broken"
    looks = [p for p in broken.iterdir() if p.is_file() and p.name.startswith(LOOK_PREFIX)] if broken.is_dir() else []
    if not looks:
        return {"count": 0, "last": ""}
    newest = max(p.stat().st_mtime for p in looks)
    return {"count": len(looks), "last": time.strftime("%Y-%m-%d %H:%M", time.localtime(newest))}


def remakes_words(remakes) -> str:
    """Intention: the card's words for the count - "not measured" with no vault, the count (zero as zero), and
    when the last one was."""
    if not isinstance(remakes, dict):
        return "not measured"
    return f"{remakes.get('count', 0)}" + (f" · last {remakes['last']}" if remakes.get("last") else "")
