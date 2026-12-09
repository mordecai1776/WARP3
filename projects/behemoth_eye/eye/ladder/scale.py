# WARP3/projects/behemoth_eye/eye/ladder/scale.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/scale.py
#  Used by   : eye/ladder/two_reads.py (read_one, read_many - every look's row ends with its scale part);
#              eye/adapters.py (scale_width); eye/tests/test_a_look_carries_the_exact_size_of_what_it_sees.py.
#  Uses      : numpy.
#  Description:
#    WHAT THE LADDER DIVIDED AWAY, GIVEN BACK TO EVERY LOOK EXACTLY. The ladder reads each channel against its own
#    power of two (ValueLadder.frame) - the right way to see shape at any size - but nothing passed that power on, so
#    a quiet sound and a loud one, a dark picture and a bright one, read the same (BUILD_LOG 2817: loudness from a
#    sound alone 0.48 right; with the frame given back, 1.00). Every look's row now ends with its channel's frame,
#    the ladder's own whole number - nothing squashed or rounded, so what was divided away can be put back.
#    ONLY THE FRAME. The piece's own size, number kind, rate and channel count reach the Eye already, exactly, in its
#    metadata side (the record's own bytes, read through the same ladder). Putting them in every look as well was
#    tried (2026-12-09, archive/2026-12-09_eye_scale_part_with_record) and measured in the lab: the per-modality
#    concepts gained, but the one network reading the shared space lost badly (a_mid 0.885 -> 0.595, crossed
#    0.882 -> 0.621) - big numbers the same in every look swamped what the look saw once mapped into the space.
#  User intention (Andrew, 2026-12-08 23:41 "I never asked for that but good to be caught"; 23:46 "WE ARE GOING FOR
#    EXACTLY RECREATION TO GO TO THE EYE"; 2026-12-09 10:28 "Do the things still waiting").
# ============================================================================
"""The power of two a look's channel was divided by, kept in its row."""
from __future__ import annotations

import numpy as np


def scale_width(shape) -> int:
    """Intention: how many numbers a look's scale part has - its channel's frame, whatever the shape."""
    del shape
    return 1


def scale_part(side, channel: int) -> np.ndarray:
    """Intention: a look's scale part - its channel's frame, the ladder's own whole number."""
    return np.asarray([float(side.ladder.frame[int(channel)])], dtype=np.float64)
