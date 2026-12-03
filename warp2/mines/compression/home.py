# WARP3/warp2/mines/compression/home.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/compression/home.py
#  Used by   : warp2/mines/compression/{knobs,dig,best,samples}.py;
#              warp2/room/compression_mine_job.py; the tests.
#  Uses      : (stdlib) pathlib.
#  Description:
#    WHERE THE COMPRESSION MINE KEEPS WHAT IT HAS DUG: state/mines/compression/
#      readings.jsonl - every reading ever taken, in order, never thrown away;
#      best.json      - what stands as best now, which the live code reads;
#      samples.json   - the real files the readings are taken on.
#  User intention (Andrew, 2026-11-29 15:19): "There should also be a mine for
#    the internal compression." BUILD_LOG 2427.
# ============================================================================
"""Where the compression mine keeps its readings, its best and its samples."""
from __future__ import annotations

from pathlib import Path

FOLDER = ("mines", "compression")
READINGS = "readings.jsonl"
BEST = "best.json"
SAMPLES = "samples.json"


def mine_home(state) -> Path:
    """Intention: the mine's folder under the state, made when it is first asked for."""
    home = Path(state)
    for part in FOLDER:
        home = home / part
    home.mkdir(parents=True, exist_ok=True)
    return home
