# WARP3/warp2/pieces_book/tests/test_box_rules_hold_only_rules_that_pay.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/tests/test_box_rules_hold_only_rules_that_pay.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/pieces_book/miner.py (_Search, _box_rules, _box_candidates); numpy.
#  Description:
#    The box rules a stretch keeps are the same, in the same order, as when every rule tried was held at once - but
#    now a rule that does not pay the first time it is tried is let go (its gain can only fall as the kept ways grow).
#    Checked against the old way, written out here, on stretches with add, subtract and step patterns.
#  User intention (Andrew, 2026-12-07 16:14): keep the system small; a job must not starve the rest of the machine.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.pieces_book import miner


def _old_box_rules(s, masks, near):
    """Intention: the way it was - every rule tried held as packed bits, then picked one at a time."""
    cands = list(miner._box_candidates(masks, near))
    packed = {d: np.packbits(s.hits(d)) for d in cands if d not in s.kept}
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
    """Intention: fields where some follow an add rule, some a step, the rest noise."""
    rng = np.random.default_rng(seed)
    f = rng.integers(0, 256, 4000).astype(np.uint8)
    for i in range(3, f.size, 3):
        f[i] = (int(f[i - 1]) + int(f[i - 2])) % 256
    for i in range(5, f.size, 7):
        f[i] = (int(f[i - 2]) - int(f[i - 4])) % 256
    return f


def test_the_same_rules_are_kept_in_the_same_order():
    """Intention: new and old keep exactly the same ways for the same stretch and settings."""
    for seed in (1, 2, 3):
        f = _stretch(seed)
        new, old = miner._Search(f), miner._Search(f)
        masks = [(1,), (2,), (1, 2)]
        miner._box_rules(new, masks, 4)
        _old_box_rules(old, masks, 4)
        assert new.kept == old.kept
        assert np.array_equal(new.right, old.right)


def test_a_rule_that_does_not_pay_is_not_held():
    """Intention: on pure noise nothing pays, and nothing is kept."""
    f = np.random.default_rng(9).integers(0, 256, 4000).astype(np.uint8)
    s = miner._Search(f)
    miner._box_rules(s, [(1,)], 3)
    assert s.kept == []
