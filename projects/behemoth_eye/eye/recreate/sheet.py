# WARP3/projects/behemoth_eye/eye/recreate/sheet.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/sheet.py
#  Used by   : eye/tools/recreate_pictures.py.
#  Uses      : recreate/leftover.py (lay), recreate/pattern_book.py, eye/painter.py (looks_by_level); numpy, PIL;
#              warp2/record/kept_file.py (write_kept).
#  Description:
#    The found concepts made visible, so a person can name them: each concept's pattern drawn as a small grey
#    picture (laid as one look, the way it is laid when a picture is recreated), and one list saying, for each
#    concept, how often it was laid and where it was found (picture, level, place).
#    (BUILD_LOG 2283) The bigger concepts too: each drawn as its look and the looks inside it, laid coarse to fine.
#  User intention (Andrew, 2026-11-26 15:31): "all of the smaller concepts in the image that we have not labeled
#    yet" - shown, to be labeled.
# ============================================================================
"""Each found concept as a small picture, and where it was found."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from ..painter import looks_by_level
from . import leftover
from .pattern_book import PatternBook
from warp2.record.kept_file import write_kept


def pattern_picture(pattern: np.ndarray, side: int) -> np.ndarray:
    """Intention: one pattern laid as the one look of a small square canvas, stretched to the full grey range."""
    look = looks_by_level((side, side))[0][0]
    canvas = leftover.lay(np.zeros((1, side, side)), [look], pattern.reshape(1, 1, -1))[0]
    spread = float(np.abs(canvas).max())
    return np.clip(np.rint((canvas / spread if spread > 0 else canvas) * 127.5 + 127.5), 0, 255).astype(np.uint8)


def write(book: PatternBook, folder: Path, side: int) -> Path:
    """Intention: every concept's picture and the list of where each was found, in `folder`; gives the list's path."""
    from PIL import Image
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    listed = []
    for at, name in enumerate(book.names):
        file = f"{at:04d}.png"
        Image.fromarray(pattern_picture(book.patterns[at], side), "L").save(folder / file)
        listed.append({"name": name, "picture": file, "laid": int(book.laid.get(name, 0)),
                       "found": book.found.get(name, [])})
    path = folder / "found_concepts.json"
    write_kept(path, listed, indent=1)   # whole, under a temporary name, never torn (BUILD_LOG 2285)
    return path


def group_picture(pattern: np.ndarray, side: int, points: int) -> np.ndarray:
    """Intention: one bigger concept drawn - its look laid, then each look inside it over that - stretched to the
    full grey range; a flat grey square when a canvas of this size has no such arrangement."""
    levels = looks_by_level((side, side))
    canvas = np.zeros((1, side, side))
    parts = np.asarray(pattern, dtype=np.float64).reshape(-1, points)
    if len(levels) > 1 and len(parts) == 1 + len(levels[1]):
        canvas = leftover.lay(canvas, levels[0], parts[:1].reshape(1, 1, -1))
        shown = leftover.read(canvas, levels[1])
        canvas = leftover.lay(canvas, levels[1], shown + parts[1:].reshape(len(levels[1]), 1, -1))
    spread = float(np.abs(canvas).max())
    return np.clip(np.rint((canvas[0] / spread if spread > 0 else canvas[0]) * 127.5 + 127.5), 0, 255).astype(np.uint8)


def write_groups(groups, folder: Path, side: int, points: int) -> Path:
    """Intention: every bigger concept's picture and the list of where each was found, in `folder`."""
    from PIL import Image
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    listed = []
    for at, name in enumerate(groups.names):
        file = f"{at:04d}.png"
        Image.fromarray(group_picture(groups.patterns[at], side, points), "L").save(folder / file)
        listed.append({"name": name, "picture": file, "held": int(groups.held.get(name, 0)),
                       "found": groups.found.get(name, [])})
    path = folder / "found_groups.json"
    write_kept(path, listed, indent=1)   # whole, under a temporary name, never torn (BUILD_LOG 2285)
    return path
