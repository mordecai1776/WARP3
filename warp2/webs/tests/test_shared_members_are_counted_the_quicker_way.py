# WARP3/warp2/webs/tests/test_shared_members_are_counted_the_quicker_way.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_shared_members_are_counted_the_quicker_way.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/shared_counts.py (by_member, by_bits, shared_counts, held_by);
#              warp2/webs/web_tags.py (_shared, match); warp2/webs/order.py (carry); warp2/webs/home.py (db).
#  Description:
#    The webs step counted, member by member, how many members two webs
#    share - 1,279 s (match_names) and 1,796 s (carry_order) of the
#    2026-12-13 turn, with 933 meaning webs and each thing in about 130 of
#    them. BUILD_LOG 2934 counts the same with each web as one number of
#    bits when that takes fewer steps. Here: both ways give the same counts
#    on many made-up webs; the way with fewer steps is the one taken (member
#    by member for thinly shared webs, bits for large webs that overlap a
#    lot); a set that names a member twice is still counted as before; and
#    matching names and carrying a record give what they gave.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time." (2026-12-13
#    21:54): "Then continue".
# ============================================================================
from __future__ import annotations

import random

from warp2.webs import shared_counts as counting
from warp2.webs.shared_counts import by_bits, by_member, held_by, shared_counts


def _webs(seed: int, webs: int, things: int, share: float, prefix: str) -> dict:
    """Intention: made-up webs - each holds about `share` of the things."""
    r = random.Random(seed)
    return {f"{prefix}{w}": {f"thing {k}" for k in range(things) if r.random() < share} for w in range(webs)}


def test_both_ways_give_the_same_counts():
    """Intention: every group against every set, only where they share - the same numbers either way."""
    for seed, (webs, things, share) in enumerate([(1, 1, 1.0), (3, 10, 0.5), (12, 200, 0.4), (30, 50, 0.05),
                                                  (8, 500, 0.9), (40, 300, 0.2)]):
        sets = _webs(seed, webs, things, share, "old ")
        groups = list(_webs(seed + 100, webs + 2, things + 5, share, "new ").values())
        want = by_member(groups, sets)
        assert by_bits(groups, sets) == want, seed
        assert shared_counts(groups, sets) == want, seed
        assert all(0 not in counts.values() for counts in want)
    assert shared_counts([], {"a": {"x"}}) == [] and shared_counts([{"x"}], {}) == [{}]
    assert by_bits([{"nobody holds this"}, set()], {"a": {"x"}, "b": set()}) == [{}, {}]
    assert held_by({"a": {"x", "y"}, "b": {"y"}}) == {"x": 1, "y": 2}


def test_the_way_with_fewer_steps_is_taken(monkeypatch):
    """Intention: large webs that overlap a lot go by bits; thinly shared webs go member by member; a set or a
    group that may name a member twice goes member by member, counted as before."""
    took = []
    member, bits = counting.by_member, counting.by_bits
    monkeypatch.setattr(counting, "by_member", lambda g, s: (took.append("member"), member(g, s))[1])
    monkeypatch.setattr(counting, "by_bits", lambda g, s: (took.append("bits"), bits(g, s))[1])
    dense = _webs(1, 6, 400, 0.8, "old ")
    assert shared_counts(list(_webs(2, 6, 400, 0.8, "new ").values()), dense) and took == ["bits"]
    many = 50  # fault: ok many webs of one thing each - no two share anything but a web and its own group
    thin = {f"old {w}": {f"thing {w}"} for w in range(many)}
    assert shared_counts([{f"thing {w}"} for w in range(many)], thin) and took == ["bits", "member"]
    twice = {"a": ["x", "x", "y"], "b": ["y"]}
    assert shared_counts([{"x", "y"}] * 9, twice)[0] == {"a": 3, "b": 1} and took[-1] == "member"
    assert shared_counts([["x", "x"]] * 9, {"a": {"x"}, "b": {"x"}})[0] == {"a": 2, "b": 2} and took[-1] == "member"


def test_matching_names_gives_what_it_gave_by_either_way(monkeypatch):
    """Intention: web_tags.match on large overlapping webs (counted by bits) is the match counted member by member."""
    from warp2.webs import web_tags
    before = _webs(5, 14, 600, 0.6, "meaning:")
    groups = [sorted(members) for members in _webs(6, 16, 620, 0.6, "g").values()] + [sorted(before["meaning:3"])]
    took = []
    bits = counting.by_bits
    monkeypatch.setattr(counting, "by_bits", lambda g, s: (took.append("bits"), bits(g, s))[1])
    now = web_tags.match(before, groups, 0.3, "meaning", 7)
    assert took == ["bits"]
    monkeypatch.setattr(counting, "shared_counts", counting.by_member)
    assert web_tags._shared(groups, before) == by_bits([set(g) for g in groups], before)
    assert web_tags.match(before, groups, 0.3, "meaning", 7) == now
    assert ("meaning:3", "") in now, "a group that is an old web keeps its name"


def test_carrying_a_record_gives_what_it_gave_by_either_way(tmp_path, monkeypatch):
    """Intention: order.carry hands each old web's record to the new webs in the same shares, however counted."""
    from warp2.webs import order
    from warp2.webs.home import db

    def carried(way) -> list:
        """Intention: the records after one carry, counted the given way, from the same start."""
        monkeypatch.setattr(counting, "shared_counts", way)
        con = db(tmp_path / way.__name__)
        old = _webs(8, 9, 500, 0.7, "old ")
        new = _webs(9, 11, 500, 0.7, "new ")
        with con:
            con.executemany("INSERT OR REPLACE INTO web_use VALUES (?, ?, ?, ?, ?)",
                            [(w, "code", "given", 3.0 + k, 5.0 + k) for k, w in enumerate(old) if k % 2 == 0])
            order.carry(con, old, new)
        rows = sorted(con.execute("SELECT web, kind, origin, got, n FROM web_use"))
        con.close()
        return rows
    by_the_bits, by_the_member = carried(by_bits), carried(by_member)
    assert by_the_bits == by_the_member and len(by_the_bits) == 11
    assert all(web.startswith("new ") for web, _k, _o, _g, _n in by_the_bits)
