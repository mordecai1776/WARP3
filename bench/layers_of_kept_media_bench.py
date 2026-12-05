# WARP3/bench/layers_of_kept_media_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/layers_of_kept_media_bench.py
#  Used by   : run by hand or through the command lane: python -B bench/layers_of_kept_media_bench.py <how many of
#              each kind> ; writes state/diagnostics/layers_of_kept_media.json. BUILD_LOG 2583.
#  Uses      : projects/behemoth_eye/eye/made_of/layers.py (layered, Said), warp2/tags/media/door.py (kept media,
#              read only); numpy.
#  Description:
#    A MEASURE, NOT A PART OF THE WARP. Kept sounds, pictures and video frames, spread evenly over what is kept,
#    are each read in layers (layers.py). For each: that it came back exactly, where the data cut its layers,
#    how much of the coarsest layer is left after its repeats are lifted into tags, and the same for that layer
#    shuffled (what chance alone gives). The gap between the two is the structure of text's kind that the
#    coarse layer has.
#  User intention (Andrew, 2026-12-03 17:29): "We need to make structures like that for the other modalities."
#    (17:36): "then continue".
# ============================================================================
"""Kept sounds, pictures and video frames read in layers: exact, and how far the coarse layer lifts beyond chance."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import layers  # noqa: E402
from warp2.tags.media.door import _tuple_place, media_door_of  # noqa: E402

HOME = ROOT / "state" / "store" / "media_small"
OUT = ROOT / "state" / "diagnostics" / "layers_of_kept_media.json"
KINDS = ("sound samples", "picture", "video")


class KeptMedia:
    """Intention: kept items of each kind, spread evenly over the store, read and never written."""

    def __init__(self, home: Path) -> None:
        """Intention: the store's folder, and the door its kept items are read through."""
        self.home = home
        self.door = media_door_of(home)

    def spread(self, each: int) -> dict:
        """Intention: `each` items of every kind, taken evenly across the names so no one dataset fills the measure."""
        found = {kind: [] for kind in KINDS}
        for name in sorted(os.listdir(self.home / "items")):
            try:
                kept = json.loads((self.home / "items" / name).read_text(encoding="utf-8"))
            except (OSError, ValueError):  # fault: ok - an item being written this moment is passed over; this only measures
                continue
            if kept.get("modality") in found:
                found[kept["modality"]].append(kept)
        return {kind: [items[at * len(items) // each] for at in range(min(each, len(items)))] for kind, items in found.items()}

    def one_plane(self, kept: dict) -> np.ndarray:
        """Intention: the item's numbers - a sound whole; a picture's or a video frame's first colour, row by row."""
        if kept.get("frame_places"):
            data = np.asarray(self.door.book.at(_tuple_place(kept["frame_places"][0])))
        elif kept.get("place"):
            data = np.asarray(self.door.book.at(_tuple_place(kept["place"])))
        else:
            with self.door.codec_picture(kept["codec_place"]) as picture:
                data = np.moveaxis(np.asarray(picture), -1, 0)
        return data if kept.get("modality") == "sound samples" else data[0]


def measured(kind: str, kept: dict, data: np.ndarray) -> dict:
    """Intention: one item's layers in plain numbers, with the coarsest layer beside the same layer shuffled."""
    began = time.monotonic()
    made = layers.layered(data)
    told = made.told()
    row = {"kind": kind, "subject": kept.get("subject"), "values": int(data.size), "exact": made.back().tobytes() == data.tobytes(),
           "layers": [(one["shift"], one["width"]) for one in told], "seconds": 0.0}
    if made.layers:
        coarse = made.layers[0]
        shuffled = layers.Said(np.random.default_rng(0).permutation(coarse.values), coarse.width)
        plain = data.size * made.whole.bits
        row.update({"coarse_left": round(told[0]["left_share"], 4), "coarse_tags": told[0]["tags"],
                    "coarse_left_shuffled": round(shuffled.left.size / coarse.values.size, 4),
                    "bits_share_of_plain": round(sum(one["bits"] for one in told) / plain, 4)})
    row["seconds"] = round(time.monotonic() - began, 1)
    return row


def run(each: int) -> list:
    """Intention: every chosen item measured, said as it is done, and all of it written once at the end."""
    media = KeptMedia(HOME)
    rows = []
    for kind, items in media.spread(each).items():
        for kept in items:
            try:
                row = measured(kind, kept, media.one_plane(kept))
            except Exception as error:  # fault: ok - one item that will not open is named in the measure, not hidden
                row = {"kind": kind, "subject": kept.get("subject"), "error": repr(error)}
            rows.append(row)
            print(json.dumps(row), flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return rows


if __name__ == "__main__":
    run(int(sys.argv[1]))
