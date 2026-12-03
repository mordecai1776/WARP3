# WARP3/warp2/vault/mined/home.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/home.py
#  Used by   : warp2/vault/mined/touch.py; warp2/pieces_book/warp_turn.py; tests/.
#  Uses      : (stdlib) pathlib.
#  Description:
#    WHERE THE MINE'S STORE IS: the folder `mined` inside the state's vault
#    folder (state/vault, the same folder `python -m warp2.run vault` keeps
#    its packs in). One definition, so every part looks in the same place.
#  User intention (Andrew, 2026-11-20 03:35): "It should be using the vault as storage for the
#    mine". BUILD_LOG 0345v.
# ============================================================================
"""The folder in the vault where the mine's store is kept."""
from __future__ import annotations

from pathlib import Path

VAULT, MINED = "vault", "mined"


def mined_home(state) -> Path:
    """Intention: the mine's folder in the vault of this state."""
    return Path(state) / VAULT / MINED
