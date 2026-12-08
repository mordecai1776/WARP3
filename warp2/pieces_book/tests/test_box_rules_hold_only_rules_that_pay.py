# WARP3/warp2/pieces_book/tests/test_box_rules_hold_only_rules_that_pay.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/tests/test_box_rules_hold_only_rules_that_pay.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/pieces_book/miner.py (_Search, _Order, _Held, _box_rules, _box_candidates); numpy.
#  Description:
#    The add-and-subtract rules a stretch keeps are the same, in the same order, as when every rule tried was held at
#    once and the distances were asked 1, 2, 3 ...; but a rule that does not pay the first time is let go (its gain
#    can only fall), and the distances are asked strongest repeat first. Checked against the old way, written out
#    here. The rules asked are exactly the old set; the strongest distance's rules come first; a setting tried is held
#    as bits that give back the same fields.
#  User intention (Andrew, 2026-12-07 21:51): "That's just bad design fix that." - the miner ran out of memory.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.pieces_book import miner


def _old_candidates(masks, near):
    """Intention: the rules the old search asked, in its order."""
    for m in masks:
        for a in range(1, near + 1):
            yield ("st", m, a)
            for b in range(1, near + 1):
                if b != a:
                    yield ("df", m, a, b)
                if b > a:
                    yield ("sm", m, a, b)


def _old_box_rules(s, masks, near):
    """Intention: the way it was - every rule tried held as packed bits, then picked one at a time."""
    packed = {d: np.packbits(s.hits(d)) for d in _old_candidates(masks, near) if d not in s.kept}
    while True:
        best, best_gain = None, s.floor - 1
        for d, bits in packed.items():
            gain = s.gain(np.unpackbits(bits)[:s.S].astype(bool))
            if gain > best_gain:
                best, best_gain = d, gain
        if best is None:
            return
        s.keep(best, np.unpackbits(packed.pop(best))[:s.S].astype(bool))


def _stretch(seed: int) -> np.ndarray:
    """Intention: fields where some follow an add rule, some a subtract rule, the rest noise."""
    rng = np.random.default_rng(seed)
    f = rng.integers(0, 256, 4000).astype(np.uint8)
    for i in range(3, f.size, 3):
        f[i] = (int(f[i - 1]) + int(f[i - 2])) % 256
    for i in range(5, f.size, 7):
        f[i] = (int(f[i - 2]) - int(f[i - 4])) % 256
    return f


def test_the_same_rules_are_kept():
    """Intention: new and old keep exactly the same ways and get the same fields right."""
    for seed in (1, 2, 3):
        f = _stretch(seed)
        new, old = miner._Search(f), miner._Search(f)
        masks, near = [(1,), (2,), (1, 2)], 4
        miner._box_rules(new, masks, miner._Order(miner._distances(new), near).near)
        _old_box_rules(old, masks, near)
        assert sorted(new.kept) == sorted(old.kept)
        assert np.array_equal(new.right, old.right)


def test_the_same_rules_are_asked_strongest_distance_first():
    """Intention: the set of rules asked is the old set; the strongest distance's one-distance rule comes first."""
    masks, near = [(1,), (2,)], 5
    common = [(4, 90), (2, 40), (1, 10)]
    order = miner._Order(common, near).near
    assert order[:3] == [4, 2, 1]
    asked = list(miner._box_candidates(masks, order))
    assert sorted(asked) == sorted(_old_candidates(masks, near))
    assert len(asked) == len(set(asked))
    assert asked[0] == ("st", (1,), 4)


def test_a_rule_that_does_not_pay_is_not_held():
    """Intention: on pure noise nothing pays, and nothing is kept."""
    f = np.random.default_rng(9).integers(0, 256, 4000).astype(np.uint8)
    s = miner._Search(f)
    miner._box_rules(s, [(1,)], miner._Order(miner._distances(s), 3).near)
    assert s.kept == []


def test_a_held_setting_gives_back_its_fields():
    """Intention: a setting held as bits gives back exactly the fields it got right, and how many."""
    h = np.random.default_rng(5).random(1001) < 0.3
    held = miner._Held(h)
    assert np.array_equal(held.fields(), h) and held.count == int(h.sum())
