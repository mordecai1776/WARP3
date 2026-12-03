# WARP3/projects/centering_image/dedup.py
#
# Mirror of warp2/ask/dedup.py for centering_image subsystem.
from __future__ import annotations

import sys
from pathlib import Path

_warp2_root = Path(__file__).resolve().parents[2]
if str(_warp2_root) not in sys.path:
    sys.path.insert(0, str(_warp2_root))

from warp2.ask.dedup import (
    content_hash,
    dhash,
    hamming_distance,
    dhash_similarity,
    ImageDeduplicator,
)

__all__ = [
    "content_hash",
    "dhash",
    "hamming_distance",
    "dhash_similarity",
    "ImageDeduplicator",
]
