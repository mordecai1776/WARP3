# WARP3/bench/repeats_in_any_kind_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/repeats_in_any_kind_bench.py
#  Used by   : run by hand: python -B bench/repeats_in_any_kind_bench.py (from WARP3). BUILD_LOG 2582.
#  Uses      : warp2/corpus/grammar.py (lift - the warp's own repeats-into-tags), warp2/tags/media/door.py (the
#              small form of a kept sound and picture, read only); numpy.
#  Description:
#    A MEASURE, NOT A PART OF THE WARP. Text is usable dehydrated because its pieces come back: the same lifting
#    of repeats into tags that is run on text is run here on one kept sound and one kept picture, read several
#    ways, and beside each the same values shuffled (what chance alone gives). It says, for each way of reading,
#    how much of the input is left after lifting and how long the longest tag is.
#  User intention (Andrew, 2026-12-03 17:29): "for text it is easy it does have that structure. We need to make
#    structures like that for the other modalities."
# ============================================================================
"""How much text-like structure (repeats that lift into tags) each way of reading a sound and a picture has."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from warp2.corpus import grammar  # noqa: E402
from warp2.tags.media.door import _tuple_place, media_door_of  # noqa: E402

HOME = ROOT / "state" / "store" / "media_small"
SOUND = "1-13571-A-46_cb24857618f53a33.json"      # Intention: one kept ESC-50 clip (church bells), 5 s.
PICTURE = ".tmp-f0k1n1f0_c6373fba5fdaaf09.json"   # Intention: one kept reference picture, 374 x 500.


class Kept:
    """Intention: one kept item's numbers, read from the small form and nothing written."""

    def __init__(self, home: Path) -> None:
        """Intention: the store's folder, and the door its kept items are read through."""
        self.home = home
        self.door = media_door_of(home)

    def numbers(self, name: str) -> np.ndarray:
        """Intention: the item as whole numbers, from its place in the book or its kept picture."""
        kept = json.loads((self.home / "items" / name).read_text(encoding="utf-8"))
        if kept.get("place"):
            return np.asarray(self.door.book.at(_tuple_place(kept["place"]))).astype(np.int64)
        with self.door.codec_picture(kept["codec_place"]) as picture:
            return np.moveaxis(np.asarray(picture), -1, 0).astype(np.int64)


class Lifted:
    """Intention: what the warp's own lifting leaves of one sequence."""

    def __init__(self, sequence) -> None:
        """Intention: the sequence lifted once, here, so every question asked of it after reads the same lifting."""
        sequence = np.asarray(sequence).astype(np.int64).ravel()
        kinds, symbols = np.unique(sequence, return_inverse=True)
        base = int(kinds.size)
        left, parts = grammar.lift(symbols.astype(np.int64), base)
        size = np.ones(base + parts.shape[0], dtype=np.int64)
        for at, (first, second) in enumerate(parts):
            size[base + at] = size[first] + size[second]
        self.left_share = 100.0 * left.size / sequence.size
        self.longest = int(size.max())
        self.tags = int(parts.shape[0])


def beside_chance(name: str, sequence) -> dict:
    """Intention: one way of reading, as it is and with the same values shuffled - the gap is the structure."""
    sequence = np.asarray(sequence).astype(np.int64).ravel()
    real = Lifted(sequence)
    chance = Lifted(np.random.default_rng(0).permutation(sequence))
    row = {"way": name, "left": round(real.left_share, 1), "longest": real.longest, "tags": real.tags,
           "shuffled_left": round(chance.left_share, 1), "shuffled_longest": chance.longest}
    print(row, flush=True)
    return row


def run() -> list:
    """Intention: text, then the sound and the picture each read whole and read in layers."""
    kept = Kept(HOME)
    text = b"".join(p.read_bytes() for p in sorted((ROOT / "docs").glob("*.md")) if p.name != "BUILD_LOG.md")
    rows = [beside_chance("text bytes", np.frombuffer(text, dtype=np.uint8))]
    sound = kept.numbers(SOUND).ravel()
    change = np.diff(sound, prepend=sound[:1])
    rows += [beside_chance("sound: samples as they are", sound),
             beside_chance("sound: change from the last sample", change),
             beside_chance("sound: direction only (up, same, down)", np.sign(change) + 1),
             beside_chance("sound: top byte of each sample", sound >> 8)]   # fault: ok the byte the dtype is made of
    picture = kept.numbers(PICTURE)
    rows += [beside_chance("picture: one colour as it is", picture[0]),
             beside_chance("picture: change along the row", np.diff(picture[0], axis=1, prepend=picture[0][:, :1])),
             beside_chance("picture: top half of each byte", picture[0] >> 4)]   # fault: ok half of the byte, for the measure only
    return rows


if __name__ == "__main__":
    run()
