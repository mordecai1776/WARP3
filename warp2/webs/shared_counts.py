# WARP3/warp2/webs/shared_counts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/shared_counts.py
#  Used by   : warp2/webs/web_tags.py (_shared - how many members each group found this turn shares with each
#              web already there); warp2/webs/order.py (carry - how many of an old web's members each new web
#              holds); warp2/webs/tests/test_shared_members_are_counted_the_quicker_way.py.
#  Uses      : numpy (a set of members as one number of bits).
#              BUILD_LOG 3064: a dict's keys view counts as a set (no member twice), so the
#              meaning webs' `before`, now views, still go the quicker way.
#  Description:
#    How many members two sets share, for every set of one list against
#    every set of another - only where they share any. Two ways give the
#    same counts. BY MEMBER: each member is looked up once in the sets that
#    hold it (quick when each member is in few sets). BY BITS: each set is
#    one whole number whose bit k is member k, and two sets are met and
#    counted in one step each (quick when the sets are large and each member
#    is in many of them - the meaning webs: 933 webs, each thing in about
#    130 of them). Which way is taken is counted, not set: the one that
#    takes fewer steps.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time." (2026-12-13
#    21:54, to the Eye not being taught while the webs step holds the
#    runner): "Then continue".
# ============================================================================
"""How many members every two sets share - counted member by member or as bits, whichever takes fewer steps."""
from __future__ import annotations

from collections.abc import KeysView

# Intention (BUILD_LOG 3064): what holds each member at most once - a set, or the keys of a dict.
SET_LIKE = (set, frozenset, KeysView)


def held_by(sets: dict) -> dict:
    """Intention: for each member, how many of these sets hold it."""
    count: dict = {}
    for members in sets.values():
        for member in members:
            count[member] = count.get(member, 0) + 1
    return count


def by_member(groups: list, sets: dict) -> list:
    """[{set id: members shared}] for each group - each member looked up in the sets that hold it.

    Intention: the way web_tags._shared and order.carry counted before (BUILD_LOG 696, and 2026-11-22), kept as it
    was: its steps are the members of the groups times the sets each is in.
    """
    holders: dict = {}
    for sid, members in sets.items():
        for member in members:
            holders.setdefault(member, []).append(sid)
    out = []
    for group in groups:
        counts: dict = {}
        for member in group:
            for sid in holders.get(member, ()):
                counts[sid] = counts.get(sid, 0) + 1
        out.append(counts)
    return out


def by_bits(groups: list, sets: dict) -> list:
    """[{set id: members shared}] for each group - each set one number of bits, two sets met and counted at once.

    Intention (BUILD_LOG 2934): the same counts as `by_member`. A member of a group that no set holds shares with
    nothing and is left out of the bits.
    """
    import numpy as np
    place: dict = {}
    for members in sets.values():
        for member in members:
            if member not in place:
                place[member] = len(place)
    size = len(place)

    def bits(members) -> int:
        """Intention: the members that have a place, as one number."""
        at = [place[m] for m in members if m in place]
        if not at:
            return 0
        on = np.zeros(size, dtype=np.uint8)
        on[np.asarray(at, dtype=np.int64)] = 1
        return int.from_bytes(np.packbits(on, bitorder="little").tobytes(), "little")

    held = [(sid, bits(members)) for sid, members in sets.items()]
    out = []
    for group in groups:
        mine, counts = bits(group), {}
        if mine:
            for sid, theirs in held:
                shared = (mine & theirs).bit_count()
                if shared:
                    counts[sid] = shared
        out.append(counts)
    return out


def shared_counts(groups: list, sets: dict) -> list:
    """[{set id: members shared}] for each group, only for the sets it shares a member with.

    Intention (BUILD_LOG 2934): `groups` are sets of members; `sets` is {id: set of members}. The way that takes
    fewer steps is taken: by member, the members of the groups times the sets each is in; by bits, every group
    against every set. Counted from what is given, so small or thinly shared webs go member by member as before
    and the meaning webs (each thing in about 130 of 933 webs) go by bits - match_names took 1,279 s and
    carry_order 1,796 s of a turn counting them member by member (journal, 2026-12-13).
    A group or a set given as anything but a set (or a dict's keys, BUILD_LOG 3064) may name a member twice, which
    the member way counts twice: that is counted by member, as before.
    """
    if not groups or not sets:
        return [{} for _ in groups]
    if not all(isinstance(members, SET_LIKE) for members in list(sets.values()) + list(groups)):
        return by_member(groups, sets)
    count = held_by(sets)
    steps_by_member = sum(count.get(member, 0) for group in groups for member in group)
    if steps_by_member <= len(groups) * len(sets):
        return by_member(groups, sets)
    return by_bits(groups, sets)
