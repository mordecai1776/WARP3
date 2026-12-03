# WARP3/bench/float_fields_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/float_fields_bench.py
#  Used by   : nobody - a bench is run by hand and reports; nothing imports it.
#  Uses      : warp2/tags/structure/{float_fields,made_of,written}.py; projects/behemoth_eye/eye/held_small/
#              {kept_back,book}.py (the Eye's kept-back tensors, read the documented way); numpy, zlib;
#              (stdlib) sqlite3, sys, time, pathlib.
#  Description:
#    THE EYE'S OWN KEPT-BACK TENSORS AGAINST THE FIELDS FORM - the biggest pile of bytes in the whole tree, about
#    59,426 MB of them, nearly all in form 0 (plain values).
#    Each tensor is read back the documented way, taken apart into its three fields (sign, exponent, digits),
#    written with the ways and the coder, read back out of those bytes alone and compared BIT FOR BIT - because a
#    weight that came back merely equal is not the same weight when two bit patterns can both be not-a-number.
#    zlib is reported beside it so the number has something to stand against.
#    Nothing is written and no book is touched: the kept-back book is opened only to read.
#    Run: python bench/float_fields_bench.py <state> [how many tensors] [most numbers]
#  User intention (Andrew, 2026-12-01): "we need to use tags like this for all structure types that we can find
#    as well"; and the Eye's kept-back forms are the pile to get small. BUILD_LOG 2487.
# ============================================================================
"""The Eye's kept-back tensors priced as their three fields, against zlib and against raw."""
from __future__ import annotations

import sqlite3
import sys
import time
import zlib
from pathlib import Path


def main(args: list) -> None:
    """Intention: a spread of kept-back tensors, each said as it is known."""
    import numpy as np
    from warp2.tags.structure.float_fields import back_together, parts_of
    from warp2.tags.structure.made_of import Made
    from warp2.tags.structure.written import Reading, Writing
    state = Path(args[0])
    how_many = int(args[1]) if len(args) > 1 else 12
    most = int(args[2]) if len(args) > 2 else 200000
    found = sorted(state.rglob("kept.sqlite3"), key=lambda one: -one.stat().st_size)
    if not found:
        print("no kept-back index found under", state, flush=True)
        return
    home = found[0].parent
    print(f"the kept-back folder: {home}  (its index is {found[0].stat().st_size:,} bytes)", flush=True)
    index = sqlite3.connect(found[0], timeout=60.0)
    # Intention: the index keeps a dtype the way numpy spells it short - '<f4', not 'float32' - so which rows
    # are floating is asked of numpy and not of the spelling. Asking SQL for 'float%' found none of 704,457.
    held = index.execute("SELECT kept_tag, dtype, shape FROM kept WHERE form = 0 ORDER BY at").fetchall()
    index.close()
    rows = [row for row in held if np.dtype(str(row[1])).kind == "f"]
    print(f"{len(rows):,} kept-back tensors in plain values with a floating kind, of {len(held):,} in plain "
          f"values", flush=True)
    if not rows:
        return
    if len(rows) <= how_many:
        chosen = rows
    else:
        # Intention: spread across the whole index, not the first few - the oldest kept-back tensors are the
        # smallest pairs and say nothing about the pile.
        stride = len(rows) / float(how_many)
        chosen = [rows[int(at * stride)] for at in range(how_many)]
    from projects.behemoth_eye.eye.held_small.book import TensorBook
    book = TensorBook(home / "book", keep_back=False)
    whole_raw = whole_new = whole_zlib = 0
    exact = True
    # Intention: ONE READING ACROSS ALL OF THEM, as a book would have. A tensor of five hundred numbers written
    # with a reading of its own pays the whole cost of learning and gains nothing - measured 2026-12-01, those
    # came out at about 1.0 of raw. The ways are not written down, so a book rebuilds one reading for all its
    # tensors and every tensor after the first is written against what the ones before it taught.
    shared = Writing(Made(lambda thing: thing))
    shared_raw = 0
    for kept_tag, dtype, shape in chosen:
        try:
            values = book.get(bytes(kept_tag))
        except Exception as why:   # fault: ok this tensor's page is gone or unreadable; the rest are measured
            print(f"  (one skipped: {why})", flush=True)
            continue
        held = np.ascontiguousarray(values)
        if held.dtype.kind != "f" or held.size == 0 or held.size > most:
            continue
        raw = held.tobytes()
        began = time.perf_counter()
        parts = parts_of(held)
        writing = Writing(Made(lambda thing: thing))
        for kind, part in parts:
            writing.put(kind, part)
        new = writing.done()
        reading = Reading(Made(lambda thing: thing), new)
        got = [(kind, reading.get(kind)) for kind, _part in parts]
        same = (back_together(got, held.dtype, held.shape).view(np.uint8).tolist()
                == held.view(np.uint8).tolist())
        exact = exact and same
        squeezed = len(zlib.compress(raw, 9))
        for kind, part in parts:
            shared.put(kind, part)
        shared_raw += len(raw)
        whole_raw += len(raw)
        whole_new += len(new)
        whole_zlib += squeezed
        print(f"  {held.size:>9,} {str(held.dtype):<8} raw {len(raw):>10,}  zlib {squeezed:>10,} "
              f"({squeezed / len(raw):.3f})  FIELDS {len(new):>10,} ({len(new) / len(raw):.3f})  "
              f"bit for bit: {same}  {time.perf_counter() - began:.0f} s", flush=True)
    book.close() if hasattr(book, "close") else None
    if whole_raw:
        print(f"all of them: raw {whole_raw:,}, zlib {whole_zlib:,} ({whole_zlib / whole_raw:.3f}), "
              f"THE FIELDS FORM {whole_new:,} ({whole_new / whole_raw:.3f}); every one bit for bit: {exact}",
              flush=True)
        one = len(shared.done())
        print(f"ALL OF THEM IN ONE READING, as a book would: {shared_raw:,} raw -> {one:,} "
              f"({one / shared_raw:.3f} of raw, against zlib's {whole_zlib / whole_raw:.3f} and "
              f"{whole_new / whole_raw:.3f} with a reading each)", flush=True)
        print("ONLY THE TENSORS ABOVE ARE MEASURED - the pile is about 59,426 MB.", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
