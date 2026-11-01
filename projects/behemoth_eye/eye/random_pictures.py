# WARP2/projects/behemoth_eye/eye/random_pictures.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/random_pictures.py
#  Used by   : eye/whole_lessons.py (three random pictures taught as "not" a
#              picture's subject, with each lesson).
#  Uses      : eye/synthetic/making.py (void, near_miss, _range, _cast),
#              eye/heads (Metadata); numpy.
#  Description:
#    Randomly generated pictures made from a picture, new ones every time:
#      * void       — random values across the picture's own range;
#      * smooth     — a random field of a few colours, smoothly spread over
#                     the picture's size (shapes and colour without any
#                     subject);
#      * near miss  — the picture's own values, cut in quarters along each
#                     side and shuffled (its colours and textures kept, its
#                     subject broken).
#    Each is a piece the Eye can take, its record saying it was generated
#    and from what, with no tag-tokens on it.
#  User intention (Andrew, 2026-10-03): "We should add randomly generated
#    images to the training as well". Measured (build log 243): these three,
#    taught as "not", lifted the held-out cat-vs-rest rank score from 0.46-0.50
#    to 0.57-0.77.
# ============================================================================
"""Random pictures made from a picture, to teach what a subject is not."""
from __future__ import annotations

import numpy as np

from .synthetic.making import _cast, _range, near_miss, void

KINDS = ("void", "smooth", "near miss")


def smooth(array: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """A few random colours over a coarse grid, spread smoothly over the picture's size.

    Intention: the grid is a quarter of the picture's shorter sides at most
    (four points a side for a picture, fewer for a tiny one), so the field
    has broad shapes; its values are spread by straight-line weighting
    between grid points, across the picture's own range.
    """
    low, high = _range(array)
    lead, sides = array.shape[:-2], array.shape[-2:]
    points = [max(2, min(4, n)) for n in sides]
    coarse = rng.uniform(low, high, size=tuple(lead) + tuple(points))
    out = coarse
    for axis, (n, p) in enumerate(zip(sides, points)):
        where = np.linspace(0, p - 1, n)
        lower = np.floor(where).astype(int)
        upper = np.minimum(lower + 1, p - 1)
        part = (where - lower).reshape([-1 if i == axis else 1 for i in range(2)])
        ax = len(lead) + axis
        out = np.take(out, lower, axis=ax) * (1 - part) + np.take(out, upper, axis=ax) * part
    return _cast(out, array)


def random_pieces(eye, taken, rng: np.random.Generator | None = None) -> list:
    """One of each kind, as pieces the Eye takes; new ones each call (unless `rng` is given).

    Intention: the made piece's record says it was generated, how, and from
    what; tag-tokens are left off (nothing on a random picture is named).
    """
    from .heads import Metadata
    rng = rng if rng is not None else np.random.default_rng()
    array = np.asarray(taken.data)
    source = taken.metadata.origin.source or taken.metadata.origin.maker or taken.modality
    makers = {"void": void, "smooth": smooth, "near miss": near_miss}
    out = []
    for kind in KINDS:
        meta = Metadata.from_dict(taken.metadata.as_dict())
        meta.origin.how, meta.origin.derived_from = "generated", [str(source)]
        meta.extra["made"] = f"random {kind}"
        if "nodes" in meta.extra:
            meta.extra["nodes"] = []
        out.append(eye.heads.take(taken.modality, makers[kind](array, rng), meta))
    return out
