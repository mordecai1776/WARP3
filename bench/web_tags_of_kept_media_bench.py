# WARP3/bench/web_tags_of_kept_media_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/web_tags_of_kept_media_bench.py
#  Used by   : run by hand or through the command lane: python -B bench/web_tags_of_kept_media_bench.py <how many
#              sounds> ; writes state/diagnostics/web_tags_of_kept_media.json. BUILD_LOG 2586.
#  Uses      : projects/behemoth_eye/eye/made_of/web_tags.py (WebBook), warp2/tags/media/door.py (kept media, read
#              only); numpy.
#  Description:
#    A MEASURE, NOT A PART OF THE WARP. Kept sounds are written one after another against ONE book of web tags.
#    For each: that it came back exactly, the form it was written in, how much of its coarse shape the book
#    filled BEFORE it was read (what the sounds before it had already given - the sharing a web tag is for), how
#    much after, how many new web tags it made, and how many entries it took beside the same coarse values
#    shuffled (chance). The first sound is filled by nothing; the question is what the later ones are filled by.
#  User intention (Andrew, 2026-12-03 18:04): "is there a web tag equilvent" - "Then get that in there".
# ============================================================================
"""Kept sounds written against one book of web tags: exact, and how much earlier sounds had already filled."""
from __future__ import annotations

import glob
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import web_tags  # noqa: E402
from warp2.tags.media.door import _tuple_place, media_door_of  # noqa: E402

HOME = ROOT / "state" / "store" / "media_small"
OUT = ROOT / "state" / "diagnostics" / "web_tags_of_kept_media.json"
SOUND_NAMES = "[1-5]-*-[A-Z]-*_*.json"   # Intention: how the kept ESC-50 clips are named; each is checked to be a sound.


def kept_sounds(many: int) -> list:
    """Intention: `many` kept sounds spread evenly over the ones the store has, found by name (reading every
    item's record to find them took 13 minutes on 2026-12-03)."""
    names = sorted(glob.glob(str(HOME / "items" / SOUND_NAMES)))
    chosen = [names[at * len(names) // many] for at in range(min(many, len(names)))]
    found = [json.loads(Path(name).read_text(encoding="utf-8")) for name in chosen]
    return [kept for kept in found if kept.get("modality") == "sound samples" and kept.get("place")]


def run(many: int) -> list:
    """Intention: each sound written against the same book, said as it is done, all of it written at the end."""
    door = media_door_of(HOME)
    book = web_tags.WebBook()
    rows = []
    for kept in kept_sounds(many):
        data = np.asarray(door.book.at(_tuple_place(kept["place"])))
        began = time.monotonic()
        written = book.write(data)
        # Intention: the yardstick - the same coarse values shuffled, written against the same book (chance alone).
        form = book.forms[written["form"]]
        shuffled = np.random.default_rng(0).permutation(form.read(written["entries"]))
        row = {"subject": kept.get("subject"), "values": int(data.size), "form": written["form"],
               "entries_shuffled": len(form.written(shuffled)),
               "exact": book.read(written).tobytes() == data.tobytes(),
               "filled_before": round(written["filled_before"], 4), "filled": round(written["filled"], 4),
               "new_web_tags": written["new_web_tags"], "entries": len(written["entries"]),
               "web_tags_in_book": sum(len(form.parts) for form in book.forms.values()),
               "forms_in_book": len(book.forms), "seconds": round(time.monotonic() - began, 1)}
        rows.append(row)
        print(json.dumps(row), flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return rows


if __name__ == "__main__":
    run(int(sys.argv[1]))
