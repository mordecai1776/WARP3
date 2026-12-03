# WARP3/bench/entry_fields_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/entry_fields_bench.py
#  Used by   : nobody - a bench is run by hand and reports; nothing imports it.
#  Uses      : warp2/tags/structure/{entry_fields,web_tags,made_of}.py; warp2/equation_book/kept_files.py
#              (what the segment really takes on disk); (stdlib) sys, time, pathlib.
#  Description:
#    WHAT THE RECORD'S OWN NUMBERS ARE WORTH SAID AS FIELDS, measured against what the record spends on them now.
#    A kept segment is one run of written numbers - a web tag, a step in the order, then one number per place of
#    the tag's form it did not fix. The record writes them as varints, flat. This reads the same numbers with each
#    one keeping WHICH FIELD OF WHICH FORM it is, and prices them with the weighted ways
#    (warp2/tags/structure/made_of.py), against the same numbers said as whole entries.
#    It writes nothing and changes nothing. Run: python bench/entry_fields_bench.py <state> [how many segments]
#  User intention (Andrew, 2026-12-01): "we need to use tags like this for all structure types that we can find
#    as well" - and his standing rule that a claim is a measurement or it is nothing. BUILD_LOG 2483.
# ============================================================================
"""What the record's numbers are worth said as fields of their forms, against what it spends on them now."""
from __future__ import annotations

import sys
import time
from pathlib import Path


def main(args: list) -> None:
    """Intention: the oldest segments read in order, each priced three ways, each line said as it is known."""
    from warp2.equation_book import kept_files
    from warp2.tags.structure import entry_fields, web_tags
    from warp2.tags.structure.made_of import Made
    state = Path(args[0])
    lane = web_tags.lane_of(state)
    done = lane.record()
    began = time.perf_counter()
    book = lane.book(done)
    print(f"the book read in {time.perf_counter() - began:.0f} s: {len(book.web_tags):,} web tags, "
          f"{len(book.forms):,} forms", flush=True)
    names = web_tags.segment_names(done)[:int(args[1]) if len(args) > 1 else 3]
    for name in names:
        began = time.perf_counter()
        entries = entry_fields.entries_in(lane, book, done, name)
        read_in = time.perf_counter() - began
        try:
            on_disk = len(bytes(kept_files.read(lane.home / done[name]["small"])))
        except Exception:  # fault: ok the segment's own file is gone (sent to the corpus); its bytes are the same
            from warp2.tags.dehydrated.small_bytes import segment_bytes
            on_disk = len(bytes(segment_bytes(lane.home, done[name]["small"])))
        fields, whole = Made(entry_fields.parts_of), Made(entry_fields.whole_entries)
        began = time.perf_counter()
        for entry in entries:
            fields.read(entry)
            whole.read(entry)
        took = time.perf_counter() - began
        said, said_whole = fields.says(), whole.says()
        as_fields = said["bits"] / 8.0
        as_whole = said_whole["bits"] / 8.0
        print(f"{name}: {len(entries):,} entries, {said['parts']:,} fields "
              f"({said['parts_a_thing']} a entry, {said['kinds']:,} kinds)", flush=True)
        print(f"  the record spends now        {on_disk:>12,} bytes", flush=True)
        print(f"  said as whole entries        {as_whole:>12,.0f} bytes   "
              f"{as_whole / on_disk:.3f} of it   (carried by {said_whole['leading']})", flush=True)
        print(f"  SAID AS THE FIELDS THEY ARE  {as_fields:>12,.0f} bytes   "
              f"{as_fields / on_disk:.3f} of it   (carried by {said['leading']})", flush=True)
        for way, weight in sorted(said["weights"].items(), key=lambda pair: -pair[1]):
            print(f"      {way:<26} {weight:.4f}", flush=True)
        print(f"  read in {read_in:.1f} s, priced in {took:.1f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
