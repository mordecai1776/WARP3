# WARP2/projects/behemoth_eye/eye/picture_codes.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_codes.py
#  Used by   : eye/warp_pictures.py (every painter lesson and every drawing).
#  Uses      : numpy; (stdlib) hashlib.
#  Description:
#    Each picture's own code, mixed into what the painter is asked by. The
#    painter was asked by the same words for every cat, so the closest it
#    could come to all of them at once was their average: a grey blur. With
#    each picture's own code beside the words, it learns each cat as its own
#    picture, and a drawing picks one cat by picking its code (Generative
#    Latent Optimization, Bojanowski et al. 2017, with fixed codes).
#    A code is drawn from the picture's name, so the same picture always has
#    the same code, on any machine, after any restart — nothing to save.
#  User intention (Andrew, 2026-10-04): "Then we need to get it all working and
#    then get back to the image things." Measured that day (plain painter,
#    32 px, 26 cats and 24 other pictures, 20 rounds, 3 seeds): the drawing's
#    error to its closest cat 0.0175 / 0.0166 / 0.0181 without codes, 0.0075 /
#    0.0074 / 0.0073 with them; the drawing went from a grey blur to a cat's
#    shape.
# ============================================================================
"""Each picture's own code beside the words the painter is asked by."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np


def code_of(name: str, width: int) -> np.ndarray:
    """Intention: a unit-length code of `width` numbers, the same every time for the same picture name (seeded by its digest)."""
    seed = int.from_bytes(hashlib.sha256(str(name).encode("utf-8")).digest()[:8], "little")
    code = np.random.default_rng(seed).normal(0.0, 1.0, int(width))
    return code / np.linalg.norm(code)


def key_of(path) -> str:
    """Intention: what names a picture for its code — its file name (pictures are kept under their own digest, so it is the picture's)."""
    return Path(str(path)).name


def with_code(conditioning, path):
    """The words' answer and the picture's code, mixed at equal length; the answer as it is when there is no picture or no answer.

    Intention: the code is scaled to the answer's own length and the two
    are added and divided by the square root of two, so the mix is as long
    as the answer was (measured mix: build note above). The words still say
    "cat"; the code says which cat.
    """
    if conditioning is None or path is None:
        return conditioning
    answer = np.asarray(conditioning, dtype=np.float64).reshape(-1)
    length = float(np.linalg.norm(answer))
    if length <= 0.0:
        return conditioning
    return (answer + code_of(key_of(path), answer.size) * length) / np.sqrt(2.0)


def drawn_from(paths: list, seed: int):
    """Intention: the picture whose code a drawing with this seed uses — the seed picks among the subject's pictures, in the order they were taught; None when there are none."""
    kept = [p for p in (paths or []) if p]
    return kept[int(seed) % len(kept)] if kept else None
