# WARP3/bench/fields_written_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/fields_written_bench.py
#  Used by   : nobody - a bench is run by hand and reports; nothing imports it.
#  Uses      : warp2/tags/structure/{entry_fields,web_tags,made_of,written}.py;
#              warp2/tags/dehydrated/small_bytes.py (the record's own bytes); (stdlib) sys, time.
#  Description:
#    THE BYTE-FOR-BYTE PROOF. A live segment of the record is read as the fields it is made of, written in the
#    fields form, read back out of those bytes alone, and then the RECORD'S OWN BYTES ARE REBUILT from what came
#    back and compared with the bytes on disk. If they are the same bytes, the fields form carries everything
#    the record's form carries and the size it comes to is a real size and not a reading.
#    Nothing is written to disk by this bench and the record is not touched.
#    Run: python bench/fields_written_bench.py <state> [how many segments] [sizes]
#    With "sizes" it writes but does not read back - for a run over the whole record, where the proof is the
#    slower half of the work and has already been done on eight segments spread across it.
#  User intention (Andrew, 2026-12-01 06:00): "then lets get it done" - written, with a byte-for-byte proof.
#    BUILD_LOG 2486.
# ============================================================================
"""A live segment written in the fields form, read back, and the record's own bytes rebuilt from it."""
from __future__ import annotations

import sys
import time
from pathlib import Path


def main(args: list) -> None:
    """Intention: each segment proved on its own and said as it is known, so a long run reports as it goes."""
    from warp2.tags.dehydrated.small_bytes import segment_bytes
    from warp2.tags.structure import entry_fields, web_tags
    from warp2.tags.structure.made_of import Made
    from warp2.tags.structure.written import Writing
    state = Path(args[0])
    proving = "sizes" not in args
    lane = web_tags.lane_of(state)
    done = lane.record()
    began = time.perf_counter()
    book = lane.book(done)
    print(f"the book read in {time.perf_counter() - began:.0f} s: {len(book.web_tags):,} web tags", flush=True)
    every = web_tags.segment_names(done)
    how_many = int(args[1]) if len(args) > 1 else 2
    if how_many >= len(every):
        names = every
    else:
        # Intention: SPREAD ACROSS THE WHOLE RECORD, not the first few. The oldest segments are the smallest and
        # the youngest carry the most kinds; a run over the first few would say nothing about the record. An even
        # stride takes the record's own shape at whatever size the time allows.
        stride = len(every) / float(how_many)
        names = [every[int(at * stride)] for at in range(how_many)]
    print(f"the record has {len(every):,} segments; {len(names)} of them read, spread across it", flush=True)
    whole_record = sum(int(done[name].get("bytes") or 0) for name in every)
    if whole_record:
        print(f"what the record spends on all of them: {whole_record:,} bytes", flush=True)
    whole_now = whole_new = 0
    for name in names:
        was = bytes(segment_bytes(lane.home, done[name]["small"]))
        entries = entry_fields.entries_in(lane, book, done, name)
        began = time.perf_counter()
        writing = Writing(Made(entry_fields.parts_of))
        for entry in entries:
            for kind, part in entry:
                writing.put(kind, part)
        raw = writing.done()
        wrote_in = time.perf_counter() - began
        began = time.perf_counter()
        if proving:
            back = entry_fields.entries_back(book, Made(entry_fields.parts_of), raw, len(entries))
            same_parts = back == entries
            rebuilt = entry_fields.as_the_record_wrote_it(book, back)
            same_bytes = rebuilt == was
        else:
            # Intention: over the WHOLE record the proof is the slower half of the work and it is already done
            # on eight segments spread across it. A run that only wants the sizes says so, and says that it did.
            back, same_parts, same_bytes, rebuilt = None, None, None, b""
        read_in = time.perf_counter() - began
        whole_now += len(was)
        whole_new += len(raw)
        print(f"{name}: {len(entries):,} entries, {writing.guessed + writing.spelled:,} parts "
              f"({writing.guessed:,} guessed right, {writing.spelled:,} spelled out), "
              f"{writing.places.how_many():,} places", flush=True)
        print(f"  the record spends    {len(was):>12,} bytes", flush=True)
        print(f"  THE FIELDS FORM      {len(raw):>12,} bytes   {len(raw) / len(was):.3f} of it", flush=True)
        if proving:
            print(f"  the parts came back the same: {same_parts}", flush=True)
            if same_bytes:
                print("  THE RECORD'S OWN BYTES REBUILT THE SAME: True", flush=True)
            else:
                print(f"  THE RECORD'S OWN BYTES REBUILT THE SAME: False ({_where(was, rebuilt)})", flush=True)
            print(f"  written in {wrote_in:.1f} s, read back in {read_in:.1f} s", flush=True)
        else:
            print(f"  (sizes only - not read back here; proved on eight segments spread across the record)"
                  f" written in {wrote_in:.1f} s", flush=True)
    if len(names) > 1:
        share = whole_new / whole_now
        print(f"all {len(names)} segments: {whole_now:,} bytes now, {whole_new:,} in the fields form, "
              f"{share:.3f} of it", flush=True)
        if whole_record:
            print(f"if that share held over the whole record: {whole_record:,} -> "
                  f"{int(whole_record * share):,} bytes. IT IS NOT MEASURED - only the segments above are.",
                  flush=True)


def _where(was: bytes, rebuilt: bytes) -> str:
    """Intention: where two runs of bytes first differ, so a failed proof says something useful instead of just
    no."""
    if len(was) != len(rebuilt):
        return f"lengths {len(was):,} and {len(rebuilt):,}"
    for at, (one, other) in enumerate(zip(was, rebuilt)):
        if one != other:
            return f"first differ at byte {at:,}: {one} against {other}"
    return "the same after all"


if __name__ == "__main__":
    main(sys.argv[1:])
