# WARP3/projects/behemoth_eye/eye/ladder/two_reads.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/two_reads.py
#  Used by   : eye/concept_cycle.py (line_of, lines_of), eye/adapters.py
#              (the adapter's width).
#  Uses      : ladder/glimpse.py, ladder/flower.py (sees_by_flower); numpy.
#  Description:
#    EVERY look's row ends with its scale part (ladder/scale.py): its channel's frame and the piece's exact size.
#    A PICTURE look is read two ways and both go to its adapter: the flower
#    of life (the circles - steady when the picture turns or changes scale)
#    and the square grid of the same place (the pixel read - the detail, and
#    steady when the picture shifts). Every other kind of look is read once,
#    as before. The adapter pair is the reader of both; it learns which to
#    lean on. BUILD_LOG 2211: a VIDEO look is read the same two ways - each
#    moment through the flowers, and on the square grid - as its frames are
#    pictures.
#  User intention (Andrew, 2026-11-08 00:18 / 01:57): "get the best we have
#    in the places they need to be" ... "build it into the warp and the eye
#    and let's get it up and running again training itself". Measured on the
#    front rig (BUILD_LOG 1370-1372): the pixel read and the circles fail in
#    opposite places - pixels break on a quarter turn (30%) and on bigger
#    pictures (45%), circles break on a shift (32%) - so both are given.
# ============================================================================
"""A picture look read two ways: the flower and the square, for its adapter."""
from __future__ import annotations

import numpy as np

from .glimpse import glimpse, glimpse_many, glimpse_width, place
from .scale import scale_part


def two_ways(modality: str, shape) -> bool:
    """Intention: a 2-D look of a modality seen through the flower - a picture, or a video's moments (BUILD_LOG
    2211) - is read two ways; everything else is read once."""
    from .flower import sees_by_flower
    return sees_by_flower(modality) and getattr(shape, "space", 0) == 2


def reads_width(shape, modality: str) -> int:
    """Intention: how many numbers the reads of one look give its adapter - two glimpses for a picture, one otherwise."""
    return glimpse_width(shape) * (2 if two_ways(modality, shape) else 1)


def split_reads(rows: np.ndarray, shape) -> tuple:
    """The flower read and the square read of picture rows, each with the place after it.

    Intention (Andrew, 2026-11-08 08:05; BUILD_LOG 1374): each read answers on its own,
    so its own adapter learns it - the circles cannot lean on the pixels and go quiet.
    `rows` is (n, 2 * glimpse + place + scale); each half comes back as (n, glimpse + place + scale) - the place
    and the scale part (ladder/scale.py) go with both reads.
    """
    w = glimpse_width(shape)
    rows = np.asarray(rows)
    where = rows[:, 2 * w:]
    return np.concatenate([rows[:, :w], where], 1), np.concatenate([rows[:, w:2 * w], where], 1)


def read_one(side, look, flower: bool) -> np.ndarray:
    """Intention: one look's row - the flower read, then (for a picture) the square read of the same place, then where it is."""
    parts = [glimpse(side.levels, side.ladder.rung, look, side.shape, flower=flower)]
    if two_ways(side.modality, side.shape):
        parts.append(glimpse(side.levels, side.ladder.rung, look, side.shape, flower=False))
    parts.append(place(look, side.shape, side.size, side.channels))
    # Intention (Andrew 2026-12-08 23:46 "WE ARE GOING FOR EXACTLY RECREATION"; ladder/scale.py): what the ladder
    # divided this channel by, and the piece's exact size, kind and rate.
    parts.append(scale_part(side, look.channel))
    return np.concatenate(parts)


def read_many(side, looks: list, flower: bool) -> list:
    """Intention: many looks' rows at once - row k is exactly read_one(side, looks[k]); the batched glimpse keeps it fast."""
    seen = [glimpse_many(side.levels, side.ladder.rung, looks, side.shape, flower=flower)]
    if two_ways(side.modality, side.shape):
        seen.append(glimpse_many(side.levels, side.ladder.rung, looks, side.shape, flower=False))
    return [np.concatenate([s[k] for s in seen] + [place(look, side.shape, side.size, side.channels),
                                                   scale_part(side, look.channel)])
            for k, look in enumerate(looks)]
