# WARP3/bench/live_lane_shadow.py
#
# ============================================================================
#  Pathway   : WARP3/bench/live_lane_shadow.py
#  Used by   : by hand - python bench/live_lane_shadow.py <state> [how many lines] [scratch folder]
#              (read only on the warp's own state; it writes nothing but its own scratch folder).
#  Uses      : warp2/tags/dehydrated/whole_lane.py (WholeLane - the record and the book as the warp keeps them),
#              segment_writer.py (SegmentWriter - a line at a time), segment_reader.py (SegmentReader - back),
#              design_search.py (chosen_design), web_tagger.py (WebTagger); (stdlib) hashlib, json, shutil, sys,
#              time, pathlib.
#  Description:
#    THE SHADOW RUN FOR THE LIVE FACT LANE. The lane's closed segments are written small already; its LIVE segment
#    (state/store/tags/tags.jsonl) is written plain and only taken in once it closes. Writing it small as each line
#    goes in is the last door of the dehydration gate, and it is the heart of the store - so before any live write
#    path is touched, this proves the shape of it on the real thing:
#      * the book is read as the warp reads it, and the live segment's lines are fed to the writer ONE AT A TIME,
#        the way a live lane would feed them, with the small bytes and the book's new page written to the scratch
#        folder every so often - as a live lane would have to, so a stop never loses more than the last few lines.
#      * then the small bytes are read back through the reader and set beside the original lines, line by line.
#        It says the first line that differs, if any.
#      * it says: how big the plain lines are, how big the small bytes and the book's new page are, how long the
#        writing took a line and the reading took a line, and what a flush cost.
#    Nothing of the warp is changed and nothing is removed. The scratch folder is made fresh each run.
#  User intention (Andrew, 2026-11-28 14:43): "Everything in the kg should be dehydrated nothing should be able to
#    go into it unless it is dehydrated". 21:59: "Then build it". BUILD_LOG 2399.
# ============================================================================
"""The live fact lane written small a line at a time, in a scratch folder, and read back line by line."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path


def lines_of(path: Path, how_many: int | None):
    """Intention: the live segment's lines as they stand, at most `how_many`."""
    with path.open("rb") as handle:
        for at, line in enumerate(handle):
            if how_many is not None and at >= how_many:
                return
            yield line


def main(args: list) -> None:
    """Intention: one shadow run - said as it goes, so a long run shows what it is doing."""
    from warp2.tags.dehydrated.design_search import chosen_design
    from warp2.tags.dehydrated.segment_reader import SegmentReader
    from warp2.tags.dehydrated.segment_writer import SegmentWriter
    from warp2.tags.dehydrated.web_tagger import WebTagger
    from warp2.tags.dehydrated.whole_lane import WholeLane
    state = Path(args[0])
    how_many = int(args[1]) if len(args) > 1 and args[1] != "all" else None
    scratch = Path(args[2]) if len(args) > 2 else state / "scratch" / "live_lane_shadow"
    tags = state / "store" / "tags"
    live = tags / "tags.jsonl"
    print(f"the live segment is {live.stat().st_size:,} bytes", flush=True)
    lane = WholeLane(tags, say=lambda text: None, form=2)
    began = time.perf_counter()
    book = lane.book(lane.record())
    print(f"the book read in {time.perf_counter() - began:.0f} s: {len(book.web_tags):,} web tags, "
          f"{len(book.signatures):,} signatures, {len(book.forms):,} web forms", flush=True)
    design = chosen_design(tags)
    tagger = WebTagger(book, settled=int(design.get("settled", 50)), near=bool(design.get("near", True)))
    writer = SegmentWriter(book, 2, tagger)
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    plain, first_prev, digest = 0, "", hashlib.sha256()
    kept = scratch / "entries.bin"
    page = scratch / "book.json"
    flushes, flush_seconds, every = 0, 0.0, 1024
    began = time.perf_counter()
    for at, line in enumerate(lines_of(live, how_many)):
        if not plain:
            first_prev = lane._prev(line)
        writer.add(line)
        digest.update(line)
        plain += len(line)
        if (at + 1) % every == 0:
            # Intention: as a live lane would have to - the bytes and the book's page on disk, so a stop loses
            # no more than the lines since the last one.
            at_flush = time.perf_counter()
            kept.write_bytes(bytes(writer.raw))
            page_bytes = book.write_page(page)
            flushes += 1
            flush_seconds += time.perf_counter() - at_flush
            if flushes % 16 == 1:
                print(f"  {at + 1:,} lines: {plain:,} plain -> {len(writer.raw):,} + {page_bytes:,} page; "
                      f"{(time.perf_counter() - began) / (at + 1) * 1000:.2f} ms a line", flush=True)
    kept.write_bytes(bytes(writer.raw))
    page_bytes = book.write_page(page)
    writing = time.perf_counter() - began
    small = len(writer.raw)
    began = time.perf_counter()
    reader = SegmentReader(book, bytes(writer.raw), writer.entries, first_prev, 2)
    same, where = True, 0
    for at, (was, now) in enumerate(zip(lines_of(live, how_many), reader.lines())):
        if was != now:
            same, where = False, at
            break
    reading = time.perf_counter() - began
    print(f"RESULT: {writer.entries:,} lines | plain {plain:,} | small {small:,} + page {page_bytes:,} "
          f"= {(small + page_bytes) / max(1, plain):.3f} of plain (the bytes alone {small / max(1, plain):.3f}) | "
          f"writing {writing / max(1, writer.entries) * 1000:.2f} ms a line ({writing:.0f} s), of which "
          f"{flush_seconds:.0f} s was {flushes:,} flushes ({flush_seconds / max(1, flushes) * 1000:.0f} ms each, "
          f"every {every:,} lines) | reading {reading / max(1, writer.entries) * 1000:.2f} ms a line | "
          f"every line the same: {same}" + ("" if same else f" (the first that differs is line {where:,})"), flush=True)
    print(f"the original lines' sha256 {digest.hexdigest()[:16]}; the scratch is {scratch}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
