# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/pool.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/pool.py
#  Used by   : compose.py (image negatives), tests.
#  Uses      : numpy, threading; spot/truth.py (load_truth).
#  Description:
#    THE IMAGE-NEGATIVE POOL — real photographs that are NOT the truth, loaded
#    once and shared.
#
#    WHY A REAL IMAGE HAS TO APPEAR ON THE NEGATIVE SIDE. Until now every
#    negative was noise of some kind. That means "does this window contain
#    natural image content at all" answered the training objective outright —
#    the largest remaining shortcut in the setup, and a strictly easier
#    question than "is this MY picture". The model can score +1 on any
#    photograph and still be perfect on the training distribution. Putting real
#    images in the negatives makes picture-vs-noise useless and forces the only
#    question the paper is actually about: is this ONE picture here.
#
#    WHY IT IS CACHED AND LOCKED. The prefetch feeder builds canvases on
#    several threads, so a lazily-populated module global would be a race: two
#    threads could both see it empty and both decode 30 PNGs, and a half-filled
#    list could be read mid-write. The cache is built under a lock and swapped
#    in whole, so a reader either sees nothing yet or sees the finished pool.
#
#    DETERMINISM IS UNAFFECTED. The pool is the same on every run (same files,
#    same order — sorted, never directory order, which is not stable across
#    machines). WHICH image a negative draws is a pure function of its counter,
#    exactly like every other choice in the void.
#  User intention (Andrew 2026-07-25):
#    "what is trained as negative has that as well along with a normal white
#    noise background and random image added as well to where it comes up some
#    times."
# ============================================================================
from __future__ import annotations

import threading
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
POOL_DIR = ROOT / "negatives_pool"

_LOCK = threading.Lock()
_CACHE: dict = {}


def load_pool(cfg, pool_dir=None) -> list:
    """The negative images at the truth's own size. Cached across calls.

    Returns a list of float32 [C,H,W] arrays in [-1,1] — the same form
    `load_truth` produces, so an image negative goes through exactly the same
    augment and embedding path a positive does. If that were not true, "which
    resize was used" would become a tell of its own.
    """
    d = Path(pool_dir) if pool_dir is not None else POOL_DIR
    key = (str(d), int(cfg.image_size), int(cfg.channels))
    hit = _CACHE.get(key)
    if hit is not None:
        return hit
    with _LOCK:
        hit = _CACHE.get(key)            # another thread may have won the race
        if hit is not None:
            return hit
        from spot.truth import load_truth
        paths = sorted(d.glob("*.png")) if d.exists() else []
        built = [load_truth(p, cfg.image_size, cfg.channels)["array"] for p in paths]
        _CACHE[key] = built              # swapped in whole, never half-filled
        return built


def pool_size(cfg, pool_dir=None) -> int:
    return len(load_pool(cfg, pool_dir))


def clear_cache() -> None:
    """Tests only. The run never needs this — the pool cannot change mid-run."""
    with _LOCK:
        _CACHE.clear()
