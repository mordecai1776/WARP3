# WARP3/warp2/vault/mined/yields.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/yields.py
#  Used by   : warp2/vault/mined/{frontier,dig}.py; warp2/pieces_book/vault_way.py; tests/.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept); (stdlib) pathlib.
#  Description:
#    WHICH PERMUTATIONS OF THE MINE PAY BEST. One small summary file in the
#    vault (yields.json) keeps four counts per setting (permutation): how many
#    compression hits it gave, how many bits it saved, how many paying points
#    it mined, and how many starters were run under it. Only these compact
#    counters are kept - never raw history. `top` ranks the settings so the
#    mining frontier (frontier.py next_group/after) explores settings that actually improve compression first,
#    then those with denser paying points, while still visiting every setting
#    (when nothing is recorded yet, the order is 0, 1, 2, ... as before).
#  User intention (Andrew, 2026-11-20): "The intention is to have a compression
#    system that continualy improves by the mapping of a mathmatical space."
# ============================================================================
"""Per-setting compression yield and mining density, so the frontier explores high-value regions first."""
from __future__ import annotations

from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

NAME = "yields.json"
EMPTY = {"hits": {}, "saved": {}, "mined": {}, "runs": {}}


def read(home) -> dict:
    """Intention: the stored per-setting yield counters, or empty counters when none exist yet."""
    raw = read_kept(Path(home) / NAME, EMPTY)
    return {k: dict(raw.get(k, {})) for k in EMPTY}


def _write(home, data: dict) -> None:
    """Intention: write the compact yield counters whole."""
    Path(home).mkdir(parents=True, exist_ok=True)
    write_kept(Path(home) / NAME, data)


def record_hits(home, by_setting: dict) -> None:
    """Intention: add compression hits and bits saved per setting: `{setting: (hits, bits_saved)}`."""
    if not by_setting or home is None:
        return
    data = read(home)
    for setting, (hits, saved) in by_setting.items():
        if hits <= 0 and saved <= 0:
            continue
        key = str(int(setting))
        data["hits"][key] = int(data["hits"].get(key, 0)) + int(hits)
        data["saved"][key] = int(data["saved"].get(key, 0)) + int(saved)
    _write(home, data)


def record_mined(home, setting: int, points_found: int, starters: int = 1) -> None:
    """Intention: add mined paying points and starters run for one setting."""
    if home is None or (points_found <= 0 and starters <= 0):
        return
    data = read(home)
    key = str(int(setting))
    data["mined"][key] = int(data["mined"].get(key, 0)) + int(points_found)
    data["runs"][key] = int(data["runs"].get(key, 0)) + int(starters)
    _write(home, data)


def score(data: dict, setting: int) -> tuple:
    """Intention: sort key (higher is better) - real compression bits saved first, then hits, then paying-point
    density, then natural ascending setting order."""
    key = str(int(setting))
    saved = int(data["saved"].get(key, 0))
    hits = int(data["hits"].get(key, 0))
    mined = int(data["mined"].get(key, 0))
    runs = int(data["runs"].get(key, 0))
    density = mined / runs if runs > 0 else 0.0
    return (saved, hits, density, -int(setting))


def top(home, count: int, limit: int = 64) -> list:
    """Intention: up to `limit` settings with positive yield, ranked highest-value first in O(k log k) where k is
    only the settings that have recorded yield (never scanning all `count` settings)."""
    data = read(home) if home is not None else EMPTY
    seen = {int(k) for bucket in data.values() for k in bucket if 0 <= int(k) < count}
    ranked = [s for s in seen if score(data, s)[:3] > (0, 0, 0.0)]
    ranked.sort(key=lambda s: score(data, s), reverse=True)
    return ranked[:limit]
