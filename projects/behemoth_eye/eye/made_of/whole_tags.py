# WARP3/projects/behemoth_eye/eye/made_of/whole_tags.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/whole_tags.py
#  Used by   : eye/made_of/door_form.py (given with every array through the door);
#              eye/made_of/tests/test_what_the_whole_array_is_like_is_given_with_it.py.
#  Uses      : numpy only.
#  Description:
#    WHAT THE WHOLE ARRAY IS LIKE, AS TAGS GIVEN WITH IT. The web tags say what is in an array PLACE BY PLACE: this
#    run of values, here. Measured 2026-12-16 on the study's 3-D solids (BUILD_LOG 3013): that is the one thing the
#    modalities which are not text do not have. Six shapes, 106 taught and 6 held: everything the Eye is given got
#    1 to 3 of 6 right, while ONE count - how much of the box is filled - got 5 of 6. The shapes are turned, so two
#    balls look no more alike place by place than a ball and a cube; what says which shape it is, is what the WHOLE
#    is like.
#    So each array is given, beside its places, a few tags that say what the whole of it is like. Each is a tag
#    with a NAME THAT IS THE SAME FOR EVERY ARRAY and a weight that is this array's own measure - Andrew's "a tag
#    given with the data is the data's own token on its own place" (eye/tags.py). So one concept stands for
#    "how full it is" in every clip, and its weight is what differs - nothing is banded, and no number is picked.
#      * <of:filled>     how much of it is not its lowest value (the solids measure).
#      * <of:kinds>      how many different values it uses, of how many numbers there are.
#      * <of:commonest>  the share the one value used most often holds.
#      * <of:rough>      how much it changes from one place to the next, against how far its values reach.
#      * <of:band:k>     how much of the whole sits at each scale - the array split into its bands by the exact
#                        reversible lifting (eye/made_of/lifted.py), so this is its frequency shape and is
#                        worked out from numbers that put the array back exactly.
#    Every one is worked out FROM the array as it is, changes nothing, and is given beside the exact form - so the
#    Eye is told what the whole is like without anything being lost from what puts it back.
#  User intention (Andrew, 2026-12-16 14:33): "it might be the tag system for the modalities other than text";
#    (14:40, to building this) "yes". (2026-11-10 18:58): the Eye should learn tags "sort of like tokens".
# ============================================================================
"""What the whole of an array is like, as tags given with it."""
from __future__ import annotations

import numpy as np

from .lifted import bands

MARK = "of"


def _tag(name: str, weight: float) -> dict:
    """Intention: one measure as a formed tag - the same name in every array, this array's own weight."""
    return {"name": f"<{MARK}:{name}>", "weight": float(weight), "holds": [], "made_of": "the whole"}


def of_the_whole(data) -> list:
    """Intention: the tags that say what this whole array is like, in one pass over it."""
    flat = np.asarray(data).ravel()
    if flat.size == 0:
        return []
    numbers = flat.astype(np.int64) if flat.dtype.kind in "iub" else flat.view(f"<u{flat.dtype.itemsize}").astype(np.int64)
    low, high = int(numbers.min()), int(numbers.max())
    values, counts = np.unique(numbers, return_counts=True)
    reach = high - low
    out = [_tag("filled", float((numbers > low).mean())),
           _tag("kinds", float(values.size) / float(numbers.size)),
           _tag("commonest", float(counts.max()) / float(numbers.size))]
    if numbers.size > 1:
        step = np.abs(np.diff(numbers)).mean()
        out.append(_tag("rough", float(step) / float(reach) if reach else 0.0))
    made, lowest = bands(numbers)
    whole = float(np.abs(numbers - int(np.median(numbers))).sum()) or 1.0
    for k, (band, _odd) in enumerate(made):
        out.append(_tag(f"band:{k}", float(np.abs(band).sum()) / whole))
    out.append(_tag("band:lowest", float(np.abs(lowest - int(np.median(lowest))).sum()) / whole if lowest.size else 0.0))
    return out
