# WARP3/bench/packs_written_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/packs_written_bench.py
#  Used by   : nobody - a bench is run by hand and reports; nothing imports it.
#  Uses      : warp2/store/small_kg/pack.py (Pack - a pack read part by part);
#              warp2/tags/structure/{made_of,written}.py; (stdlib) sys, time, pathlib.
#  Description:
#    THE SMALL KG'S PACKS AGAINST THE FIELDS FORM - the biggest thing in the tags home by far. Measured
#    2026-12-01: the home is 1,226,510,548 bytes and small_kg\\build-*\\*.pack is about 1.07 GB of it, nine and a
#    half times the corpus the record's segments live in.
#    A PACK IS ALREADY KEPT SMALL. Each part of it is a column of whole numbers written by the equation book's
#    `keep_values`, which picks the cheapest recipe it can find for that column - so this is NOT a comparison
#    against a plain form. It is the fields form against the warp's own best, which is the only comparison worth
#    making and the only one that could be fairly lost.
#    Each part is one kind, because a column is one kind of thing all the way down. The part is unfolded, written
#    with the ways and the coder, read back, and the numbers compared one for one; nothing is kept and the pack
#    is not touched.
#    Run: python bench/packs_written_bench.py <state> [most numbers a pack] [parts a pack]
#  User intention (Andrew, 2026-12-01 06:00): "then lets get it done" - and the packs are where the size is.
#    BUILD_LOG 2487.
# ============================================================================
"""The small KG's packs priced against the fields form, which is the warp's own best to beat."""
from __future__ import annotations

import sys
import time
from pathlib import Path


def main(args: list) -> None:
    """Intention: every pack of the newest build, each said as it is known, so a long run reports as it goes."""
    import numpy as np
    from warp2.store.small_kg.pack import Pack
    from warp2.tags.structure.made_of import Made
    from warp2.tags.structure.written import Reading, Writing
    state = Path(args[0])
    most = int(args[1]) if len(args) > 1 else 400000
    parts_each = int(args[2]) if len(args) > 2 else 6
    builds = sorted((state / "store" / "tags" / "dehydrated" / "web_tagged" / "small_kg").glob("build-*"))
    if not builds:
        print("no small_kg build found", flush=True)
        return
    folder = builds[-1]
    print(f"the newest build: {folder.name}", flush=True)
    whole_kept = whole_new = 0
    for path in sorted(folder.glob("*.pack"), key=lambda one: -one.stat().st_size):
        pack = Pack(path)
        # Intention: parts spread across the pack, not the first few - a pack's early parts are its smallest.
        if pack.parts <= parts_each:
            chosen = list(range(pack.parts))
        else:
            stride = pack.parts / float(parts_each)
            chosen = [int(at * stride) for at in range(parts_each)]
        kept_bytes = new_bytes = numbers = 0
        exact = True
        began = time.perf_counter()
        for number in chosen:
            try:
                column = pack.values(number)
            except Exception as why:   # fault: ok this part is a run of bytes, not a column of numbers
                continue
            held = [int(value) for value in np.asarray(column).ravel()]
            if not held or numbers >= most:
                continue
            kept = len(pack.kept(number))
            writing = Writing(Made(lambda thing: thing))
            for value in held:
                writing.put("column", value)
            raw = writing.done()
            reading = Reading(Made(lambda thing: thing), raw)
            if [reading.get("column") for _ in held] != held:
                exact = False
            kept_bytes += kept
            new_bytes += len(raw)
            numbers += len(held)
        pack.close()
        took = time.perf_counter() - began
        if not numbers:
            print(f"{path.name}: {pack.parts:,} parts, none of them a column of numbers", flush=True)
            continue
        whole_kept += kept_bytes
        whole_new += new_bytes
        print(f"{path.name}: {path.stat().st_size:,} bytes whole, {pack.parts:,} parts, "
              f"{len(chosen)} read, {numbers:,} numbers in {took:.0f} s", flush=True)
        print(f"  the equation book keeps them in  {kept_bytes:>12,} bytes", flush=True)
        print(f"  THE FIELDS FORM                  {new_bytes:>12,} bytes   {new_bytes / kept_bytes:.3f} of it"
              f"   back the same: {exact}", flush=True)
    if whole_kept:
        print(f"every pack's read parts together: {whole_kept:,} bytes kept, {whole_new:,} in the fields form, "
              f"{whole_new / whole_kept:.3f} of it. ONLY THE PARTS READ ARE MEASURED.", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
