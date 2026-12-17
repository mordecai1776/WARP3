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
#    AND EACH ONE IS ALSO NAMED BY ITS VALUE (BUILD_LOG 3017): <of:filled:3>, <of:band:0:7>. Measured 2026-12-16
#    (3016): a tag whose name is the same on every array cannot tell anything apart - three of four labels came to
#    rest on the very same four tags, and the Eye's answer moved by 0.0001 between a cube and an icosahedron. So the
#    name has to carry the value, the way a value tag carries a value (layer_tags.value_tag). Where the value sits is
#    said in STEPS over the spread that measure has shown across the arrays this book has seen (`Measures`), and how
#    many steps there are is the whole root of how many arrays that is - the same rule the door cuts its windows by
#    (door_form.windows), so no step count is set here. Measured on the study's 106 solids: naming by value told 4
#    of 6 held shapes apart where the measures alone told 1, and anything from 6 steps to 32 gave the same 4, so the
#    exact count does not matter as long as it comes from the data.
#    Every one is worked out FROM the array as it is, changes nothing, and is given beside the exact form - so the
#    Eye is told what the whole is like without anything being lost from what puts it back.
#  User intention (Andrew, 2026-12-16 14:33): "it might be the tag system for the modalities other than text";
#    (14:40, to building this) "yes". (2026-11-10 18:58): the Eye should learn tags "sort of like tokens".
# ============================================================================
"""What the whole of an array is like, as tags given with it."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .lifted import bands

MARK = "of"
# Intention: where the book of what each measure has spread over lives, beside the Eye's other books.
BOOK = ("models", "eye", "whole_measures.json")


def _tag(name: str, weight: float) -> dict:
    """Intention: one measure as a formed tag - the same name in every array, this array's own weight."""
    return {"name": f"<{MARK}:{name}>", "weight": float(weight), "holds": [], "made_of": "the whole"}


class Measures:
    """What each measure has spread over, across the arrays this book has seen."""

    def __init__(self, state=None) -> None:
        """Intention: the book beside the Eye, or no book at all (then nothing is named by its value)."""
        self.path = Path(state).joinpath(*BOOK) if state is not None else None
        self.rows: dict = {}
        if self.path is not None and self.path.is_file():
            from warp2.record.kept_file import read_kept
            kept = read_kept(self.path, dict)
            self.rows = kept.get("measures", {}) if isinstance(kept, dict) else {}

    def place(self, name: str, weight: float) -> int | None:
        """Intention: where this value sits in the spread this measure has shown - in as many steps as the whole
        root of the arrays seen; None until two arrays have been seen, when there is no spread to speak of."""
        row = self.rows.get(name)
        if row is None or int(row.get("seen", 0)) < len(("one", "another")):
            return None
        low, high = float(row["low"]), float(row["high"])
        if high <= low:
            return 0
        steps = max(1, int(math.isqrt(int(row["seen"]))))
        return int(min(steps, max(0, round((float(weight) - low) / (high - low) * steps))))

    def saw(self, tags: list) -> None:
        """Intention: this array's own measures taken into the spread, so the next array is placed against it."""
        for tag in tags:
            row = self.rows.setdefault(tag["name"], {"low": tag["weight"], "high": tag["weight"], "seen": 0})
            row["low"] = min(float(row["low"]), float(tag["weight"]))
            row["high"] = max(float(row["high"]), float(tag["weight"]))
            row["seen"] = int(row.get("seen", 0)) + 1

    def keep(self) -> None:
        """Intention: the book written where it was read from; with no book there is nothing to write."""
        if self.path is None:
            return
        from warp2.record.kept_file import write_kept
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_kept(self.path, {"measures": self.rows})


def of_the_whole(data, book: "Measures" = None) -> list:
    """Intention: the tags that say what this whole array is like, in one pass over it. With a `book` each measure
    is also given as a tag NAMED BY ITS VALUE, placed in the spread that measure has shown over the arrays seen."""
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
    if book is not None:
        # Intention: the value-named tags first - they are the ones that can tell one array from another - then the
        # book takes this array in, so the next array is placed against a spread that holds it.
        named = []
        for tag in out:
            place = book.place(tag["name"], tag["weight"])
            if place is not None:
                named.append(_tag(f"{tag['name'][len(MARK) + 2:-1]}:{place}", tag["weight"]))
        book.saw(out)
        out = named + out
    return out
