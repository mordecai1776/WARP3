# WARP3/bench/corpus_after_the_one_before_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/corpus_after_the_one_before_bench.py
#  Used by   : by hand - python bench/corpus_after_the_one_before_bench.py <state> [how many segments]
#              (READ ONLY; it says its lines and changes nothing of the warp).
#  Uses      : bench/ratio_tags_bench.py (streams_of, kept_against, ranked, as_bytes - the same taking-apart and
#              the same pricing BUILD_LOG 2393 used, so these numbers stand beside those); warp2/tags/dehydrated/
#              whole_lane.py (WholeLane - the record's own reader); warp2/equation_book/kept_files.py.
#  Description:
#    DOES THE NUMBER BEFORE SAY WHERE THE NEXT ONE SITS? The floating corpus (warp2/tags/dehydrated/floating.py)
#    is ONE order of numbers, most used first, carried from set to set and never written - the reader makes it
#    again from what it has already read. This bench prices the same real numbers against a corpus whose order is
#    MADE AFRESH FOR EACH NUMBER: the numbers that have followed THIS number before, most used first, and then
#    the rest of the corpus as it stands. Nothing more is written - the reader can build that order too, from the
#    very same history - so the only question is whether the places come out smaller.
#    Measured first on the warp's own prose, word by word (2026-12-01, with an Elias-gamma stand-in for the
#    coder): one order 401.5 KB, the followers in front 357.2 KB - 0.890. A role tier between them (the parts of
#    a sentence, BUILD_LOG 2482) made no difference at all once no number was counted twice (0.890 either way),
#    and a role tier alone was worse than the plain order (1.010) - so the roles are not in this.
#    This bench asks the same question of the record's real numbers, which is what decides it.
#  User intention (Andrew, 2026-12-01 02:04: "Table size does not matter only the part. Lets get it in") - so the
#    order may be conditioned on anything the reader can rebuild, however many orders that makes, because none of
#    them is written. 2026-11-28 18:02: "the corpus should float". BUILD_LOG 2483.
# ============================================================================
"""Real KG numbers priced against a floating corpus ordered by what followed the number before."""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bench.ratio_tags_bench import as_bytes, kept_against, ranked, streams_of   # noqa: E402


def after_each(numbers) -> dict:
    """Intention: for every number, how often each other number came straight after it - the whole history, which
    the reader has too. Andrew, 2026-12-01: the table's size does not matter; only the part does."""
    found: dict = {}
    for before, after in zip(numbers, numbers[1:]):
        found.setdefault(before, {})
        found[before][after] = found[before].get(after, 0) + 1
    return found


def place_in(number, near: list, rest_at: dict, rest_size: int) -> int:
    """Intention: where this number sits in the order [what followed the one before, most used first] + [the rest
    of the corpus, nothing counted twice] - WITHOUT building that order, which would be the whole corpus every
    number. In `near` it is simply its place there; outside it, its place in the corpus less however many of
    `near` stand in front of it there, plus all of `near` which now stands first.
    """
    for at, held in enumerate(near):
        if held == number:
            return at + 1
    mine = rest_at.get(number)
    if mine is None:
        return len(near) + rest_size + 1
    ahead = sum(1 for held in near if rest_at.get(held, rest_size) < mine)
    return len(near) + (mine + 1) - ahead


def priced_after(carried: dict, numbers: list) -> tuple:
    """Intention: this set priced against a corpus reordered for each number by what followed the one before it.

    The history grows as the set is read, exactly as the reader's would: the order used for a number is built from
    what had come before it and nothing later. Gives (bytes, back the same).
    """
    rest = ranked(carried)
    for number in numbers:
        if number not in carried:
            rest.append(number)
    rest_at = {number: at for at, number in enumerate(rest)}
    follows: dict = {}
    ordered: dict = {}
    places, before = [], None
    for number in numbers:
        near = ordered.get(before) or []
        places.append(place_in(number, near, rest_at, len(rest)))
        if before is not None:
            tally = follows.setdefault(before, {})
            tally[number] = tally.get(number, 0) + 1
            # Intention: the order of what follows `before` is kept and only remade when this number moved it -
            # the reader does the same work, and it is a handful of numbers, not the corpus.
            ordered[before] = ranked(tally)
        before = number
    # Intention: the same coder the floating corpus uses, over the places this ordering gives - so the two numbers
    # differ only by the ordering and not by how a place is written.
    medians, body, same = kept_against(list(range(1, len(rest) + 1)), places)
    new = [number for number in rest if number not in carried]
    return len(as_bytes(new)) + 2 * len(medians) + len(body), same


def main(args: list) -> None:
    """Intention: the last few real segments, each stream priced as the corpus floats now and as it floats ordered
    by what followed the number before; every line said as it is known."""
    from warp2.equation_book import kept_files
    from warp2.tags.dehydrated.whole_lane import WholeLane
    from bench.ratio_tags_bench import priced
    lane = WholeLane(Path(args[0]) / "store" / "tags", say=lambda text: None, form=2)
    done = lane.record()
    began = time.perf_counter()
    book = lane.book(done)
    print(f"the book read in {time.perf_counter() - began:.0f} s: {len(book.web_tags):,} web tags, "
          f"{len(book.signatures):,} signatures", flush=True)
    names = sorted(done)[-(int(args[1]) if len(args) > 1 else 4):]
    web_corpus, sig_corpus = {}, {}
    totals = {"now": 0, "floats": 0, "after": 0}
    for name in names:
        raw = bytes(kept_files.read(lane.home / done[name]["small"]))
        parts = streams_of(book, raw, int(done[name]["entries"]))
        sigs = [value >> 1 for value in parts["sig"]]
        for kind, numbers, carried in (("web tags", parts["web"], web_corpus), ("signatures", sigs, sig_corpus)):
            if not numbers:
                continue
            now = len(as_bytes(numbers))
            began = time.perf_counter()
            after, after_same = priced_after(dict(carried), numbers)
            took = time.perf_counter() - began
            _alone, floats, _new, _distinct, same = priced(carried, numbers)
            totals["now"] += now
            totals["floats"] += floats
            totals["after"] += after
            print(f"  {name} {kind:11} {len(numbers):>7,} numbers | as kept {now:>9,} | corpus floats {floats:>9,} "
                  f"({floats/now:.3f}) | after the one before {after:>9,} ({after/now:.3f}) "
                  f"| {'both back the same' if same and after_same else 'A READING DID NOT COME BACK'} "
                  f"| {took:.0f} s", flush=True)
    if totals["now"]:
        print(f"\nover all of it: as kept {totals['now']:,} | corpus floats {totals['floats']:,} "
              f"({totals['floats']/totals['now']:.3f}) | after the one before {totals['after']:,} "
              f"({totals['after']/totals['now']:.3f})", flush=True)
        print(f"so ordering by what followed the number before is "
              f"{totals['after']/max(1, totals['floats']):.3f} of the floating corpus as it is now", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
