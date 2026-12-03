# WARP3/projects/behemoth_eye/eye/recreate/simpler.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/simpler.py
#  Used by   : recreate/curriculum.py; recreate/tests.
#  Uses      : eye/ladder/levels.py (Levels - the ladder's own halving); numpy.
#  Description:
#    Simpler pictures from a picture. A picture halved (the ladder's own halving, ladder/levels.py) holds less: its finest
#    detail is gone. Halved again and again down to one pixel, the smallest is the simplest picture there is of
#    it. The stages run back from there: the smallest first, each twice as fine, the whole picture last.
#  User intention (Andrew, 2026-11-26 15:33): "we need to have simpler and simpler images learned on until it has
#    all concepts in the images and then get more complex from there".
# ============================================================================
"""A picture's simpler versions, simplest first."""
from __future__ import annotations

import numpy as np

from ..ladder.levels import Levels


def stages_of(picture: np.ndarray) -> list:
    """Intention: the picture's versions, simplest (smallest) first, the picture itself last - each level of the
    ladder made of it, as whole grey steps (what a picture file holds)."""
    picture = np.asarray(picture, dtype=np.uint8)
    levels = Levels(picture.astype(np.float64)).arrays
    return [np.clip(np.rint(a), 0, 255).astype(np.uint8) for a in levels[:0:-1]] + [picture]
