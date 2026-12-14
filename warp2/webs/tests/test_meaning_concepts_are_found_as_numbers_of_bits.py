# WARP3/warp2/webs/tests/test_meaning_concepts_are_found_as_numbers_of_bits.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_concepts_are_found_as_numbers_of_bits.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/meaning_webs.py (concepts, covers, _bits, _things_of).
#  Description:
#    The webs step held the runner for 5 and 10 hours a turn (2026-12-12 and
#    2026-12-13), and no Eye lesson runs while it does. Two of its steps -
#    finding the meaning webs (2,047 s) and linking each to the webs right
#    above it (about 2,800 s) - worked on Python sets of tens of thousands of
#    things, over and over. BUILD_LOG 2933 finds the same webs with each set
#    of things held as one number of bits, and works out once which web is
#    above which. Here: on many made-up sets of things and tags the webs and
#    the links are the very ones the old way gives (the old way is kept below,
#    as it was); a set of things goes to bits and back whole; only the tags
#    enough things have are made into bits; and the new way does far fewer
#    set meetings' worth of work (it is several times faster on one made-up
#    set, measured against the old way in the same run).
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time." (2026-12-13
#    21:54, to what was left not done - the Eye not being taught while the
#    webs step holds the runner): "Then continue".
# ============================================================================
from __future__ import annotations

import random
import time

from warp2.webs.meaning_webs import _bits, _things_of, concepts, covers


def _old_concepts(things: dict, least: int) -> list:
    """Intention: the way before BUILD_LOG 2933, as it was, for the comparison."""
    by_tag: dict = {}
    for subject, tags in things.items():
        for t in tags:
            by_tag.setdefault(t, set()).add(subject)
    found = {frozenset(e) for e in by_tag.values() if len(e) >= least}
    fresh = list(found)
    while fresh:
        made = []
        for e in fresh:
            for f in list(found):
                g = e & f
                if len(g) >= least and g not in found:
                    found.add(g)
                    made.append(g)
        fresh = made
    out = []
    for extent in found:
        intent = frozenset.intersection(*(frozenset(things[s]) for s in extent))
        if intent:
            out.append((extent, intent))
    return sorted(out, key=lambda c: (-len(c[0]), sorted(c[1])))


def _old_covers(found: list) -> list:
    """Intention: the way before BUILD_LOG 2933, as it was, for the comparison."""
    pairs = []
    for i, (e, _t) in enumerate(found):
        above = [j for j, (f, _u) in enumerate(found) if j != i and e < f]
        for j in above:
            if not any(k != j and e < found[k][0] < found[j][0] for k in above):
                pairs.append((j, i))
    return pairs


def _things(seed: int, count: int, tags: int, share: float) -> dict:
    """Intention: made-up things, each with some of a few tags (a thing with no tag is left out, as the reader does)."""
    r = random.Random(seed)
    made = {f"thing {k}": {f"tag {j}" for j in range(tags) if r.random() < share} for k in range(count)}
    return {subject: tagged for subject, tagged in made.items() if tagged}


def test_the_webs_and_their_links_are_the_ones_the_old_way_gives():
    """Intention: the same webs (things and tags), in the same order, and the same links, for many sets and bars."""
    seen = 0
    for seed, (count, tags, share) in enumerate([(0, 4, 0.5), (1, 3, 0.9), (7, 5, 0.5), (60, 9, 0.4), (60, 14, 0.5),
                                                 (300, 8, 0.45), (300, 12, 0.2), (500, 6, 0.8)]):
        things = _things(seed, count, tags, share)
        for least in (1, 2, max(2, count // 10), max(2, count // 3)):
            now, before = concepts(things, least), _old_concepts(things, least)
            assert now == before, (seed, least)
            assert covers(now) == _old_covers(before), (seed, least)
            seen += len(now)
    assert seen > 500, "the comparison went over many webs"


def test_two_tags_on_the_same_things_are_one_web_with_both_tags():
    """Intention: tags that the very same things have make one web; a web's tags are every tag all its things have."""
    things = {"a": {"x", "y", "z"}, "b": {"x", "y"}, "c": {"x", "y", "w"}, "d": {"w"}}
    found = concepts(things, 2)
    assert found == _old_concepts(things, 2)
    assert (frozenset({"a", "b", "c"}), frozenset({"x", "y"})) in found
    assert covers(found) == _old_covers(found)


def test_a_set_of_things_goes_to_bits_and_back_whole_and_only_tags_enough_things_have_are_made():
    """Intention: bit k is thing k; a tag fewer than `least` things have is not made into bits at all."""
    count = 21  # fault: ok a few made-up things: one tag on all, one on every other, one on a single thing
    things = {f"s{k}": ({"common"} | ({"rare"} if k == 3 else set()) | ({"half"} if k % 2 else set()))
              for k in range(count)}
    order, masks = _bits(things, 5)
    assert order == list(things) and set(masks) == {"common", "half"}
    assert _things_of(masks["common"], order) == frozenset(things)
    assert _things_of(masks["half"], order) == frozenset(s for s, t in things.items() if "half" in t)
    assert masks["half"].bit_count() == 10 and _things_of(0, order) == frozenset()
    assert _bits({}, 2) == ([], {}) and concepts({}, 2) == [] and covers([]) == []


def test_the_new_way_is_several_times_quicker_than_the_old_on_the_same_things():
    """Intention: both timed in this same run, so a busy machine slows both - the new way still takes a small part
    of the old way's time."""
    things = _things(9, 1500, 13, 0.5)
    began = time.perf_counter()
    before = _old_concepts(things, 60)
    old_took = time.perf_counter() - began
    began = time.perf_counter()
    now = concepts(things, 60)
    new_took = time.perf_counter() - began
    assert now == before and len(now) > 300
    assert new_took * 3 < old_took, (new_took, old_took)
