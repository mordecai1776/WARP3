# WARP3/bench/pages_in_one_corpus_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/pages_in_one_corpus_bench.py
#  Used by   : nobody - run by hand (and by the command lane) to price the
#              record's BOOK PAGES in one shared corpus part before anything
#              is changed.
#  Uses      : warp2/corpus/part.py (make, Part - a part's bytes from things);
#              warp2/equation_book/kept_files.py (what a page holds now).
#  Description:
#    THE ONE PART OF THE RECORD THAT IS NOT IN A SHARED CORPUS. A segment of
#    the KG lives in the corpus of tags, at 0.661 of what form 2 writes
#    (BUILD_LOG 2410), because like numbers are shared across segments. Its
#    BOOK PAGE - book-NNNN.json, .signatures, .web_tags - is kept by function
#    file by file, each page alone. This measures what the same pages would
#    take as things in ONE corpus part, where their pieces are shared, and
#    reads each back to make sure it is the very same bytes.
#    Nothing is written: this only reads and measures.
#  User intention (Andrew, 2026-11-13 21:03): "hide higher forms in each
#    things corpus of tags"; 2026-11-15 13:59: "All of its files should be
#    stored through ... compression by function". His standing rule: measure
#    on the real thing before changing what the warp writes. BUILD_LOG 2418.
# ============================================================================
"""The record's book pages priced in one shared corpus part, against what they take now."""
from __future__ import annotations

import sys
import time
from pathlib import Path

BESIDE = (".json", ".signatures", ".web_tags")


def main(args: list) -> None:
    """Intention: the last few pages of the record, each read as it is, then all of them as one part; what each
    way comes to, and whether every one of them reads back the very same bytes."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from warp2.corpus.part import TEXT, Part, make
    from warp2.equation_book import kept_files
    home = Path(args[0]) / "store" / "tags" / "dehydrated" / "web_tagged"
    how_many = int(args[1]) if len(args) > 1 else 10
    names = sorted(path.stem for path in home.glob("book-0*.json"))[-how_many:]
    things, on_disk, plain = [], 0, 0
    for stem in names:
        for end in BESIDE:
            path = home / f"{stem}{end}"
            if not path.is_file():
                continue
            on_disk += path.stat().st_size
            raw = bytes(kept_files.read(path))
            plain += len(raw)
            things.append((f"{stem}{end}", TEXT, raw))
    if not things:
        print("no pages found", flush=True)
        return
    print(f"{len(names)} pages, {len(things)} files | plain {plain:,} | on disk now, each kept by function "
          f"{on_disk:,} ({on_disk / plain:.3f})", flush=True)
    began = time.perf_counter()
    raw_part = make(things, TEXT)
    took = time.perf_counter() - began
    part = Part(None, raw=raw_part)
    same = all(bytes(part.read(name)) == held for name, _kind, held in things)
    print(f"all of them in ONE corpus part: {len(raw_part):,} ({len(raw_part) / plain:.3f} of plain, "
          f"{len(raw_part) / on_disk:.3f} of what they take now) in {took:.0f} s | every file back the same: "
          f"{same}", flush=True)
    began = time.perf_counter()
    alone = sum(len(make([thing], TEXT)) for thing in things)
    print(f"each one in a part of its own: {alone:,} ({alone / on_disk:.3f} of what they take now) in "
          f"{time.perf_counter() - began:.0f} s - the difference is what SHARING between pages is worth",
          flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
