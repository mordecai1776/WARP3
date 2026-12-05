# WARP3/bench/ratio_tags_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/ratio_tags_bench.py
#  Used by   : by hand - python bench/ratio_tags_bench.py <state> [how many segments]   (read only; says its lines).
#  Uses      : numpy; stdlib heapq, sys, time, pathlib; read only, from the warp: warp2/tags/dehydrated/whole_lane.py
#              (WholeLane - the record and the book), entry_form.py (EntryForm.needs), warp2/equation_book/
#              kept_files.py (read - a segment's bytes from its kept form). Nothing of the warp is changed.
#  Description:
#    A BENCH FOR THE FLOATING CORPUS. A kept segment of the KG is a run of whole numbers (web tag numbers, steps,
#    alterations), each written in as few bytes as it needs, against a book whose numbering is fixed once written.
#    This bench reads the last few real segments in order and prices the same numbers three ways, each read back
#    exactly before its size counts:
#      * AS KEPT NOW - the file's own bytes.
#      * EACH SET ALONE - the segment's numbers ranked by how often they stand; Zipf's law adjusted by the set's
#        own offset (the median of where its ranks sit against Zipf, for each doubling of rank); each number
#        written as the shortest whole-bit code for its place on that curve. Kept: the numbers in rank order, the
#        medians, the codes.
#      * THE CORPUS FLOATS - one order of numbers carried from segment to segment, ranked again after each by all
#        that has come so far. A segment keeps only the numbers the corpus has not met, its own offset from Zipf
#        (the medians), and the codes: each number is written by its place in the floating corpus against the
#        curve that this set's offset gives. Nothing about a number's place is written again when the corpus moves.
#    Only the web tags and the signatures are priced the new ways; the steps in order and in time stay as written.
#    A first try priced every number of the file alike and read the kept-by-function file as if it were the
#    numbers - it measured nothing; this one takes the segment apart with the warp's own book.
#    This is the dehydration layer only. The internal compression is not touched and not measured here.
#  User intention (Andrew, 2026-11-28 18:02): "the corpus should float and the web tags should be stored to a
#    ratio of the sets offset form ziffs law." 18:03: "just for dehydration". 18:58: "2 get it done".
#    2026-11-25 00:19: "Zipf's law is the universal average. We need to figure out the median of where the actual
#    data that we're working with sits within Zipf's law. Then we need to adjust that." BUILD_LOG 2392.
# ============================================================================
"""Real KG segments priced as kept now, each set against its own Zipf offset, and against a floating corpus."""
from __future__ import annotations

import heapq
import sys
import time
from pathlib import Path

import numpy as np

STEP = 16  # how finely a median is kept (a sixteenth of a bit) - the same as the tensor lanes' form
# Intention (BUILD_LOG 2393): how many bands of rank each doubling is cut into before its median is taken. 1 is a
# median a doubling, as the tensor lanes keep it. Finer bands cost 2 bytes each and correct a floating corpus's
# ranks closer to this set's own counts - the bench says how much that is worth.
BANDS = 1


def numbers_of(raw: bytes) -> list:
    """Intention: the whole numbers a kept segment is made of, in order."""
    out, number, shift = [], 0, 0
    for byte in raw:
        number |= (byte & 0x7F) << shift
        shift += 7
        if not byte & 0x80:
            out.append(number)
            number = shift = 0
    return out


def as_bytes(numbers) -> bytes:
    """Intention: whole numbers written each in as few bytes as it needs - how the segment is kept now."""
    out = bytearray()
    for number in numbers:
        while True:
            low = number & 0x7F
            number >>= 7
            out.append(low | (0x80 if number else 0))
            if not number:
                break
    return bytes(out)


def medians_of(counts: np.ndarray) -> list:
    """Intention: the set's offset from Zipf's law - for each doubling of rank, the median of where the counts at
    those ranks sit against plain Zipf, in sixteenths of a bit. A rank the set does not use counts as half a use."""
    f = np.asarray(counts, dtype=np.float64) + 0.5
    r = np.arange(1, f.size + 1, dtype=np.float64)
    zipf = f.sum() / (r * (1.0 / r).sum())
    place = np.log2(f / zipf)
    band = np.floor(np.log2(r) * BANDS).astype(np.int64)
    return [int(round(float(np.median(place[band == b])) * STEP)) if np.any(band == b) else 0
            for b in range(int(band.max()) + 1)]


def shares(size: int, medians: list) -> np.ndarray:
    """Intention: Zipf's law adjusted by the set's offset - each rank's share on that curve."""
    r = np.arange(1, size + 1, dtype=np.float64)
    band = np.floor(np.log2(r) * BANDS).astype(np.int64)
    lift = np.asarray(medians, dtype=np.float64)[np.minimum(band, len(medians) - 1)] / STEP
    w = (1.0 / r) * np.exp2(lift)
    return w / w.sum()


def lengths_of(p: np.ndarray) -> list:
    """Intention: the shortest whole-bit prefix code's length for each rank on the curve (one rank alone: one bit)."""
    n = int(p.size)
    if n == 1:
        return [1]
    parent = [-1] * (2 * n - 1)
    heap = [(float(p[i]), i) for i in range(n)]
    heapq.heapify(heap)
    at = n
    while len(heap) > 1:
        a, i = heapq.heappop(heap)
        b, j = heapq.heappop(heap)
        parent[i] = parent[j] = at
        heapq.heappush(heap, (a + b, at))
        at += 1
    depth = [0] * (2 * n - 1)
    for node in range(2 * n - 3, -1, -1):
        depth[node] = depth[parent[node]] + 1
    return depth[:n]


def codes_of(lengths: list) -> tuple:
    """Intention: each rank's code in canonical order (shorter first, then by rank), and what reading needs: for
    each length its first code, how many codes, and the ranks in code order."""
    by_code = sorted(range(len(lengths)), key=lambda i: (lengths[i], i))
    codes, first, many, start = [0] * len(lengths), {}, {}, {}
    code, prev = 0, lengths[by_code[0]]
    for at, i in enumerate(by_code):
        length = lengths[i]
        if at:
            code = (code + 1) << (length - prev)
        if length not in many:
            first[length], start[length], many[length] = code, at, 0
        many[length] += 1
        codes[i], prev = code, length
    return codes, by_code, first, many, start


def written(ranks: list, codes: list, lengths: list) -> bytes:
    """Intention: the ranks' codes one after another, as bytes."""
    out, acc, held = bytearray(), 0, 0
    for rank in ranks:
        acc = (acc << lengths[rank]) | codes[rank]
        held += lengths[rank]
        while held >= 8:
            held -= 8
            out.append((acc >> held) & 0xFF)
        acc &= (1 << held) - 1
    if held:
        out.append((acc << (8 - held)) & 0xFF)
    return bytes(out)


def read(data: bytes, count: int, by_code: list, first: dict, many: dict, start: dict) -> list:
    """Intention: the ranks back from their codes, exactly."""
    out, code, length = [], 0, 0
    for byte in data:
        for bit in (7, 6, 5, 4, 3, 2, 1, 0):
            code = (code << 1) | ((byte >> bit) & 1)
            length += 1
            if length in many and 0 <= code - first[length] < many[length]:
                out.append(by_code[start[length] + code - first[length]])
                code = length = 0
                if len(out) == count:
                    return out
    return out


def kept_against(order: list, numbers: list) -> tuple:
    """Intention: a set's numbers written by their place in `order` (every number of the set is in it) against
    Zipf adjusted by this set's own offset: (the medians, the codes' bytes, whether they read back the same)."""
    place = {number: at for at, number in enumerate(order)}
    ranks = [place[number] for number in numbers]
    counts = np.bincount(np.asarray(ranks, dtype=np.int64), minlength=len(order))
    medians = medians_of(counts)
    lengths = lengths_of(shares(len(order), medians))
    codes, by_code, first, many, start = codes_of(lengths)
    body = written(ranks, codes, lengths)
    back = [order[rank] for rank in read(body, len(ranks), by_code, first, many, start)]
    return medians, body, back == numbers


def ranked(tally: dict) -> list:
    """Intention: numbers most used first (then the smaller number first)."""
    return sorted(tally, key=lambda number: (-tally[number], number))


def streams_of(book, raw: bytes, entries: int) -> dict:
    """Intention: a kept segment taken apart the way the warp's own reader walks it (form 2), into what each
    written number IS: the entry's web tag, its step in the order, a signature's number, or a step in time. Each
    list holds the numbers exactly as written, so the four together are the segment's bytes."""
    import json
    from warp2.tags.dehydrated.entry_form import EntryForm
    out, at, needs = {"web": [], "step": [], "sig": [], "time": []}, 0, {}

    def get(place: int) -> tuple:
        """Intention: one whole number read from the bytes at `place`, seven bits a byte, and the place after it."""
        number = shift = 0
        while True:
            byte = raw[place]
            place += 1
            number |= (byte & 0x7F) << shift
            shift += 7
            if not byte & 0x80:
                return number, place
    for _ in range(entries):
        tag, at = get(at)
        out["web"].append(tag)
        form_number, filled = book.web_tags[tag]
        if form_number not in needs:
            needs[form_number] = EntryForm.needs(json.loads(book.forms[form_number]))
        step, at = get(at)
        out["step"].append(step)
        fixed = dict(filled)
        for place in range(needs[form_number]):
            if place in fixed:
                continue
            value, at = get(at)
            out["time" if value & 1 else "sig"].append(value)
    out["whole"] = at == len(raw)
    return out


def priced(carried: dict, numbers: list) -> tuple:
    """Intention: one kind of number of one segment priced two ways, each read back first: (each set alone, the
    corpus floats, how many were new to the corpus, both back the same). The corpus's tally is then moved on."""
    tally = {}
    for number in numbers:
        tally[number] = tally.get(number, 0) + 1
    own = ranked(tally)
    medians, body, same = kept_against(own, numbers)
    alone = len(as_bytes(own)) + 2 * len(medians) + len(body)
    new = [number for number in own if number not in carried]
    f_medians, f_body, f_same = kept_against(ranked(carried) + new, numbers)
    floats = len(as_bytes(new)) + 2 * len(f_medians) + len(f_body)
    for number, count in tally.items():
        carried[number] = carried.get(number, 0) + count
    return alone, floats, len(new), len(tally), same and f_same


def with_bands(bands: int, carried: dict, numbers: list) -> tuple:
    """Intention (BUILD_LOG 2393): one kind of number priced against a floating corpus with the bands of rank cut
    this fine, without moving the corpus on; (bytes, how many medians, back the same)."""
    global BANDS
    was, BANDS = BANDS, int(bands)
    try:
        new = [number for number in ranked({n: 1 for n in numbers}) if number not in carried]
        medians, body, same = kept_against(ranked(carried) + new, numbers)
        return len(as_bytes(new)) + 2 * len(medians) + len(body), len(medians), same
    finally:
        BANDS = was


def main(args: list) -> None:
    """Intention: the last few segments read in order, taken apart with the warp's own book, and the web tags and
    the signatures priced as kept now, each set alone, and against a floating corpus; each line said as it is known."""
    from warp2.equation_book import kept_files
    from warp2.tags.dehydrated.whole_lane import WholeLane
    lane = WholeLane(Path(args[0]) / "store" / "tags", say=lambda text: None, form=2)
    done = lane.record()
    began = time.perf_counter()
    book = lane.book(done)
    print(f"the book read in {time.perf_counter() - began:.0f} s: {len(book.web_tags):,} web tags, "
          f"{len(book.signatures):,} signatures, {len(book.forms):,} web forms", flush=True)
    names = sorted(done)[-(int(args[1]) if len(args) > 1 else 6):]
    web_corpus, sig_corpus = {}, {}
    totals = {"now": 0, "alone": 0, "floats": 0, "on_disk": 0}
    for at, name in enumerate(names):
        path = lane.home / done[name]["small"]
        on_disk = path.stat().st_size
        raw = bytes(kept_files.read(path))
        parts = streams_of(book, raw, int(done[name]["entries"]))
        now = {key: len(as_bytes(parts[key])) for key in ("web", "step", "sig", "time")}
        began = time.perf_counter()
        # Intention (BUILD_LOG 2393): the finer bands are priced against the corpus AS IT STANDS, before `priced`
        # moves it on with this segment's counts.
        finer = {bands: (with_bands(bands, web_corpus, parts["web"]),
                         with_bands(bands, sig_corpus, [value >> 1 for value in parts["sig"]])) for bands in (2, 4, 8)}
        web = priced(web_corpus, parts["web"])
        sig = priced(sig_corpus, [value >> 1 for value in parts["sig"]])
        took = time.perf_counter() - began
        rest = now["step"] + now["time"]
        alone, floats = web[0] + sig[0] + rest, web[1] + sig[1] + rest
        print(f"{name}: {len(parts['web']):,} entries; taken apart whole: {parts['whole'] and sum(now.values()) == len(raw)} | "
              f"kept now {len(raw):,} (on disk, kept by function: {on_disk:,}) = web tags {now['web']:,} + signatures {now['sig']:,} "
              f"+ steps {now['step']:,} + times {now['time']:,} | "
              f"WEB TAGS {web[3]:,} different: alone {web[0]:,}, floats {web[1]:,} ({web[2]:,} new) | "
              f"SIGNATURES {sig[3]:,} different: alone {sig[0]:,}, floats {sig[1]:,} ({sig[2]:,} new) | "
              f"whole segment: alone {alone:,} ({alone / len(raw):.3f}), floats {floats:,} ({floats / len(raw):.3f}) | "
              f"back the same: {web[4] and sig[4]} | {took:.0f} s", flush=True)
        for bands, ((w, wm, ws), (g, gm, gs)) in finer.items():
            whole = w + g + rest
            print(f"    floats, {bands} bands a doubling: {whole:,} ({whole / len(raw):.3f}); "
                  f"web tags {w:,} ({wm} medians), signatures {g:,} ({gm} medians); back the same: {ws and gs}", flush=True)
            if at:
                totals.setdefault(f"bands{bands}", 0)
                totals[f"bands{bands}"] += whole
        if at:   # the first segment only fills the corpus: it meets a corpus that holds nothing
            for key, size in (("now", len(raw)), ("alone", alone), ("floats", floats), ("on_disk", on_disk)):
                totals[key] += size
    if totals["now"]:
        print(f"TOTAL after the first: kept now {totals['now']:,} | each set alone {totals['alone']:,} "
              f"({totals['alone'] / totals['now']:.3f}) | the corpus floats {totals['floats']:,} "
              f"({totals['floats'] / totals['now']:.3f}) | on disk now, kept by function {totals['on_disk']:,} "
              f"({totals['on_disk'] / totals['now']:.3f})", flush=True)
        for bands in (2, 4, 8):
            got = totals.get(f"bands{bands}")
            if got:
                print(f"TOTAL floats with {bands} bands a doubling: {got:,} ({got / totals['now']:.3f})", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
