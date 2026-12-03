# WARP3/bench/ratio_segment_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/ratio_segment_bench.py
#  Used by   : nobody - run by hand (and by the command lane) to price form 3
#              on the real KG before the lane is asked for it.
#  Uses      : warp2/tags/dehydrated/{whole_lane,ratio_segment}.py;
#              warp2/equation_book/kept_files.py.
#  Description:
#    WHAT FORM 3 WOULD SAVE ON THE REAL KG. For each of the last few kept
#    segments: the form-2 bytes it holds, what it takes ON DISK now (kept by
#    function), and what form 3 comes to (ratio_segment.squeezed, which opens
#    its bytes back to the very form-2 bytes before giving them). Nothing is
#    written: this only reads and measures, so it can be run while the warp
#    is working.
#  User intention (Andrew, 2026-11-28 18:02): "the corpus should float and
#    the web tags should be stored to a ratio of the sets offset form ziffs
#    law." His standing rule: measure on the real thing before changing what
#    the warp writes. BUILD_LOG 2405.
# ============================================================================
"""Form 3 priced against what is on disk now, on the real KG's segments."""
from __future__ import annotations

import sys
import time
from pathlib import Path


def main(args: list) -> None:
    """Intention: the last few segments read with the warp's own book and priced three ways, each line said as it
    is known, then the total."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from warp2.equation_book import kept_files
    from warp2.tags.dehydrated.ratio_segment import squeezed
    from warp2.tags.dehydrated.whole_lane import WholeLane
    lane = WholeLane(Path(args[0]) / "store" / "tags", say=lambda text: None, form=2)
    done = lane.record()
    began = time.perf_counter()
    book = lane.book(done)
    print(f"the book read in {time.perf_counter() - began:.0f} s: {len(book.web_tags):,} web tags, "
          f"{len(book.signatures):,} signatures, {len(book.forms):,} web forms", flush=True)
    names = sorted(done)[-(int(args[1]) if len(args) > 1 else 6):]
    totals = {"form2": 0, "on_disk": 0, "form3": 0}
    for name in names:
        path = lane.home / done[name]["small"]
        on_disk = path.stat().st_size
        raw = bytes(kept_files.read(path))
        began = time.perf_counter()
        try:
            form = squeezed(book, raw, int(done[name]["entries"]))
        except Exception as trouble:  # noqa: BLE001 - a segment that cannot be re-coded is said and passed over
            print(f"{name}: form 3 not made - {type(trouble).__name__}: {trouble}", flush=True)
            continue
        took = time.perf_counter() - began
        # Intention (BUILD_LOG 2408): form 3's bytes are themselves offered to the function book, because the
        # segment on disk now IS function-kept - the only fair comparison is what each would take on disk.
        began_kept = time.perf_counter()
        from warp2.equation_book.keep import keep_bytes
        from warp2.equation_book.kept_files import back, chunks_of, joined
        kept = joined([keep_bytes(piece) for piece in chunks_of(form)])
        if back(kept) != form:
            print(f"{name}: form 3 did not come back from its kept form - not counted", flush=True)
            continue
        totals["form3_kept"] = totals.get("form3_kept", 0) + len(kept)
        print(f"    form 3 kept by function as well: {len(kept):,} ({len(kept) / len(form):.3f} of form 3, "
              f"{len(kept) / on_disk:.3f} of disk) in {time.perf_counter() - began_kept:.0f} s", flush=True)
        print(f"{name}: {int(done[name]['entries']):,} entries | form 2 {len(raw):,} | on disk now, kept by "
              f"function {on_disk:,} ({on_disk / len(raw):.3f}) | form 3 {len(form):,} ({len(form) / len(raw):.3f} "
              f"of form 2, {len(form) / on_disk:.3f} of disk) | opens back the same: True | {took:.1f} s", flush=True)
        for key, size in (("form2", len(raw)), ("on_disk", on_disk), ("form3", len(form))):
            totals[key] += size
    if totals["form2"]:
        print(f"TOTAL: form 2 {totals['form2']:,} | on disk now {totals['on_disk']:,} "
              f"({totals['on_disk'] / totals['form2']:.3f}) | form 3 {totals['form3']:,} "
              f"({totals['form3'] / totals['form2']:.3f} of form 2, "
              f"{totals['form3'] / totals['on_disk']:.3f} of disk)", flush=True)
        if totals.get("form3_kept"):
            print(f"TOTAL form 3 kept by function as well: {totals['form3_kept']:,} "
                  f"({totals['form3_kept'] / totals['on_disk']:.3f} of disk now)", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
