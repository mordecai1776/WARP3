# WARP3/projects/behemoth_eye/eye/tools/recreate_pictures.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tools/recreate_pictures.py
#  Used by   : by hand (BUILD_LOG 2280): python recreate_pictures.py [picture folder] [minutes] [out folder] [stages] [simple] [side] [who asks].
#  Uses      : eye/recreate (Curriculum, Recreation, PatternBook), recreate/sheet.py; numpy, torch, PIL.
#  Description:
#    The recreating curriculum run on a folder of pictures: simplest first, one line said for each pass. The book
#    of found concepts is kept (book.pt, picked up again by the next run), with each concept as a small picture and
#    a list of where it was found, for naming. `minutes` is how long it may run (0: until it is done); `stages` how many stages to go from the simplest (0: all).
#    (BUILD_LOG 2281) `simple`: that many simple pictures (recreate/simple_pictures.py, `side` pixels) are learned
#    first, all their stages; the folder's pictures come after - simple first, more complex from there.
#    (BUILD_LOG 2314) `who asks`: a kept book without the stamp is taken only when a person's name is given here;
#    every restore, taken or refused, leaves a line in restores.json beside the book.
#  User intention (Andrew, 2026-11-26 15:31-15:33): "training where it recreates a exact image ... a way to get all
#    of the smaller concepts in the image that we have not labeled yet"; "simpler and simpler images learned on
#    until it has all concepts in the images and then get more complex from there".
# ============================================================================
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parents[3]))   # projects, for the behemoth_eye package
sys.path.insert(0, str(HERE.parents[4]))   # WARP3, for projects.* and the shared atomic writer in warp2

from behemoth_eye.eye.recreate import Curriculum, PatternBook, Recreation  # noqa: E402
from behemoth_eye.eye.recreate import sheet  # noqa: E402
from behemoth_eye.eye.recreate.group_book import GroupBook  # noqa: E402
from behemoth_eye.eye.recreate.grouping import Grouping  # noqa: E402


def pictures_in(folder: Path) -> dict:
    """Intention: every PNG in the folder as (channels, high, wide) grey steps, by its name."""
    from PIL import Image
    return {p.stem: np.asarray(Image.open(p).convert("RGB")).transpose(2, 0, 1).copy()
            for p in sorted(Path(folder).glob("*.png"))}


def main(folder: str, minutes: float, out: str, stages: int = 0, simple: int = 0, side: int = 0,
         asked_by: str = "") -> None:
    """Intention: the curriculum, said as it goes; the book and its pictures kept at the end."""
    say = lambda line: print(time.strftime("%H:%M:%S"), line, flush=True)  # noqa: E731
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    kept = out / "book.pt"
    book = PatternBook.restore(torch.load(kept, weights_only=False), source=kept, asked_by=asked_by,
                               marks=out / "restores.json") if kept.is_file() else PatternBook()
    pictures = pictures_in(Path(folder))
    say(f"{len(pictures)} pictures from {folder}; {len(book)} concepts held at the start")
    until = time.time() + 60.0 * minutes if minutes else 0.0
    kept_groups = out / "groups.pt"
    groups = GroupBook.restore(torch.load(kept_groups, weights_only=False)) if kept_groups.is_file() else GroupBook()
    course = Curriculum(Recreation(book), say, Grouping(groups))
    passes = []
    if simple:
        from behemoth_eye.eye.recreate.simple_pictures import simple_pictures
        say(f"first: {simple} simple pictures of {side} pixels")
        passes += course.run(simple_pictures(simple, side), until)
        say(f"then: the {len(pictures)} pictures of the folder")
    passes += course.run(pictures, until, stages)
    torch.save(book.kept(), kept)
    listed = sheet.write(book, out / "found", 64)     # 64: only how large each concept is drawn to be looked at
    most = sorted(book.laid.items(), key=lambda kv: -kv[1])   # every one said, most first (BUILD_LOG 2285)
    say(f"done: {len(passes)} passes; {len(book)} concepts held; most laid {most}")
    torch.save(groups.kept(), kept_groups)
    points = book.patterns.shape[1] if len(book) else 0
    listed_groups = sheet.write_groups(groups, out / "found_groups", 64, points) if points else None
    most_held = sorted(groups.held.items(), key=lambda kv: -kv[1])   # every one said, most first (BUILD_LOG 2285)
    say(f"bigger concepts: {len(groups)} held; most often holding a place {most_held}")
    say(f"kept: {kept}, {kept_groups}; to look at and name: {listed}, {listed_groups}")


if __name__ == "__main__":
    root = HERE.parents[4]
    main(sys.argv[1] if len(sys.argv) > 1 else str(HERE.parents[3] / "single_point_of_truth" / "photos"),
         float(sys.argv[2]) if len(sys.argv) > 2 else 0.0,
         sys.argv[3] if len(sys.argv) > 3 else str(root / "state" / "recreate"),
         int(sys.argv[4]) if len(sys.argv) > 4 else 0,
         int(sys.argv[5]) if len(sys.argv) > 5 else 0,
         int(sys.argv[6]) if len(sys.argv) > 6 else 0,
         sys.argv[7] if len(sys.argv) > 7 else "")
