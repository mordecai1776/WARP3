# WARP3/warp2/tags/dehydrated/floating.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/floating.py
#  Used by   : nothing yet - the form the bench settled (bench/ratio_tags_bench.py, BUILD_LOG 2392 and 2393); to be
#              read by the KG's own keeping of web tags and signatures, and by the door for the small plain files.
#  Uses      : projects/behemoth_eye/eye/held_small/zipf_lane.py (lengths_of, canonical, _write, _read - the shortest
#              whole-bit codes for a curve, written and read; the same coder the tensor lanes use), numpy;
#              (stdlib) struct.
#  Description:
#    A SET OF WHOLE NUMBERS KEPT AS A RATIO OF THE SET'S OFFSET FROM ZIPF'S LAW, AGAINST A CORPUS THAT FLOATS.
#      * THE CORPUS is an order of numbers, most used first, carried from set to set. It is not written here: it
#        is made again by whoever reads, from what it already holds and the numbers each set says are new.
#      * THE SET'S OFFSET is where this set actually sits against Zipf's law: for each band of rank, the median of
#        how far the counts at those ranks are from plain Zipf, in sixteenths of a bit. Zipf is the universal
#        average; the offset is what this set is. Each doubling of rank is cut into `BANDS` bands.
#      * A NUMBER is written as the shortest whole-bit code for its PLACE IN THE CORPUS on that adjusted curve.
#        Nothing about a number's place is written again when the corpus moves - only the next set's own offset.
#    Kept for one set: how many numbers, the numbers new to the corpus, the medians, the codes. Nothing else.
#    Measured on five real KG segments (BUILD_LOG 2393): 0.810 of what is written now at 8 bands a doubling,
#    against 0.852 for the same numbers kept by function and 0.806 for ranking each set alone (which must write
#    its whole order every time). Every set read back the same.
#    This is the dehydration layer. The internal compression (the pieces book, the function book, the keeper's
#    ways) is not touched by it: those write what they write, fixed once written.
#  User intention (Andrew, 2026-11-28 18:02): "the corpus should float and the web tags should be stored to a
#    ratio of the sets offset form ziffs law." 18:03: "just for dehydration". 18:58: "2 get it done".
#    2026-11-25 00:19: "Zipf's law is the universal average. We need to figure out the median of where the actual
#    data that we're working with sits within Zipf's law. Then we need to adjust that." BUILD_LOG 2394.
# ============================================================================
"""One set of whole numbers against a floating corpus, priced by the set's own offset from Zipf's law."""
from __future__ import annotations

import struct

import numpy as np

# Intention: how finely a median is kept (a sixteenth of a bit) - as the tensor lanes keep theirs, so one reader
# of both needs one rule. A written form, not a limit.
STEP = 16   # fault: ok a written form, said in the form itself: where the mine's walk starts
# Intention (BUILD_LOG 2393): how many bands each doubling of rank is cut into before its median is taken. The
# bench priced 1, 2, 4 and 8: 8 gave 0.810 against 0.820 at 1, for about 250 bytes a set. A written form.
BANDS = 8   # fault: ok a written form, said in the form itself: where the mine's walk starts
HEAD = struct.Struct("<QLBHB")   # Intention: how many numbers, how many are new to the corpus, how many
# medians, how many bands of rank a doubling was cut into, and how finely a median was kept. The last two are
# IN THE FORM (BUILD_LOG 2436) because they are what the medians mean: a form written with eight bands read
# with four would lift the curve at the wrong ranks and give the wrong numbers back. Written down, the
# compression mine may turn them and nothing already written becomes unreadable.


class Corpus:
    """Intention: the order of numbers, carried from set to set. It holds how often each number has stood, so the
    order is made again by counting; nothing of it is written in a set's own form."""

    def __init__(self, counts: dict | None = None) -> None:
        """Intention: what has been seen so far ({number: how often}); nothing by default."""
        self.counts = dict(counts or {})
        self._order: list | None = None

    def order(self) -> list:
        """Intention: the numbers most used first, then the smaller number first - worked out once until it moves."""
        if self._order is None:
            self._order = sorted(self.counts, key=lambda number: (-self.counts[number], number))
        return self._order

    def new_in(self, numbers) -> list:
        """Intention: the numbers of a set the corpus has not met, in the order the set uses them most."""
        tally: dict = {}
        for number in numbers:
            tally[number] = tally.get(number, 0) + 1
        fresh = [number for number in tally if number not in self.counts]
        return sorted(fresh, key=lambda number: (-tally[number], number))

    def moved_on(self, numbers) -> None:
        """Intention: a set taken in - every number of it counted, so the next set is ranked by all that has come."""
        for number in numbers:
            self.counts[number] = self.counts.get(number, 0) + 1
        self._order = None


def medians_of(counts: np.ndarray, bands: int | None = None, step: int | None = None) -> list:
    """Intention: the set's offset from Zipf's law - for each band of rank, the median of where the counts at those
    ranks sit against plain Zipf, in steps of a bit. A place in the corpus this set does not use counts as
    half a use, so a band of them has an offset rather than nothing.

    Intention (BUILD_LOG 2436): the bands and the step are asked for, not read from the module, so one set can be
    kept at one value and another at another - the form each is in says which was used. Nothing given: what the
    code is written with.
    """
    bands = int(BANDS if bands is None else bands)
    step = int(STEP if step is None else step)
    f = np.asarray(counts, dtype=np.float64) + 0.5
    r = np.arange(1, f.size + 1, dtype=np.float64)
    zipf = f.sum() / (r * (1.0 / r).sum())
    place = np.log2(f / zipf)
    band = np.floor(np.log2(r) * bands).astype(np.int64)
    return [int(round(float(np.median(place[band == b])) * step)) if bool(np.any(band == b)) else 0
            for b in range(int(band.max()) + 1)]


def shares(size: int, medians: list, bands: int | None = None, step: int | None = None) -> np.ndarray:
    """Intention: Zipf's law lifted by the set's offset - each place in the corpus gets its share of the curve.

    Intention (BUILD_LOG 2436): the bands and the step come from the form the medians were read out of, so a form
    is read with the values it was written with and never with whatever the module holds now.
    """
    bands = int(BANDS if bands is None else bands)
    step = int(STEP if step is None else step)
    r = np.arange(1, size + 1, dtype=np.float64)
    band = np.floor(np.log2(r) * bands).astype(np.int64)
    lift = np.asarray(medians, dtype=np.float64)[np.minimum(band, len(medians) - 1)] / step
    w = (1.0 / r) * np.exp2(lift)
    return w / w.sum()


def _numbers(values, out: bytearray) -> None:
    """Intention: whole numbers written each in as few bytes as it needs (the lane's own way)."""
    for number in values:
        number = int(number)
        while True:
            low = number & 0x7F
            number >>= 7
            out.append(low | (0x80 if number else 0))
            if not number:
                break


def _read_numbers(raw, at: int, how_many: int) -> tuple:
    """Intention: that many whole numbers back, and the place after them."""
    out = []
    while len(out) < how_many:
        number = shift = 0
        while True:
            byte = raw[at]
            at += 1
            number |= (byte & 0x7F) << shift
            shift += 7
            if not byte & 0x80:
                break
        out.append(number)
    return out, at


def kept(corpus: Corpus, numbers) -> bytes:
    """Intention: one set in its form - read back here before it is given, so a set that would not come back the
    same is never handed on. The corpus is NOT moved on: the caller does that once the form is kept, so a form
    made and thrown away leaves the corpus as it was."""
    from projects.behemoth_eye.eye.held_small.zipf_lane import canonical, lengths_of, _write
    numbers = [int(number) for number in numbers]
    new = corpus.new_in(numbers)
    order = corpus.order() + new
    place = {number: at for at, number in enumerate(order)}
    ranks = np.asarray([place[number] for number in numbers], dtype=np.int64)
    bands, step = int(BANDS), int(STEP)
    medians = medians_of(np.bincount(ranks, minlength=len(order)), bands, step)
    lengths = lengths_of(shares(len(order), medians, bands, step))
    codes, _by_code, _first, _many, _start = canonical(lengths)
    out = bytearray(HEAD.pack(len(numbers), len(new), len(medians), bands, step))
    _numbers(new, out)
    out += struct.pack(f"<{len(medians)}h", *medians)
    out += _write(ranks, codes, lengths)
    form = bytes(out)
    if back(corpus, form)[0] != numbers:
        raise ValueError("a set did not read back the same from its floating form; it was not kept")
    return form


def back(corpus: Corpus, form: bytes) -> tuple:
    """Intention: (the set's numbers, the numbers that were new to the corpus) - exactly as they went in. The
    corpus given must hold what it held when the form was made."""
    from projects.behemoth_eye.eye.held_small.zipf_lane import canonical, lengths_of, _read
    raw = bytes(form)
    how_many, how_new, how_medians, bands, step = HEAD.unpack_from(raw, 0)
    new, at = _read_numbers(raw, HEAD.size, int(how_new))
    medians = list(struct.unpack_from(f"<{how_medians}h", raw, at))
    at += 2 * how_medians
    order = corpus.order() + new
    lengths = lengths_of(shares(len(order), medians, int(bands), int(step)))
    _codes, by_code, first, many, start = canonical(lengths)
    ranks = _read(np.frombuffer(raw, dtype=np.uint8, offset=at), int(how_many), first, many, start, by_code)
    return [order[int(rank)] for rank in ranks], new
