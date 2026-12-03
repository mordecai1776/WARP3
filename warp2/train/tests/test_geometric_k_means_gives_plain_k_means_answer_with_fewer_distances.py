# WARP3/warp2/train/tests/test_geometric_k_means_gives_plain_k_means_answer_with_fewer_distances.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_geometric_k_means_gives_plain_k_means_answer_with_fewer_distances.py
#  Used by   : the test suite.
#  Uses      : warp2/train/geometric_k_means.py; torch; (stdlib) random.
#  Description:
#    Gk-means ends with exactly the groups and centres plain k-means (every
#    item against every centre, each round) ends with from the same start -
#    in few and many places, few and many centres, clouds near and far, and
#    with a centre that ends up holding nothing - while working out far
#    fewer item-to-centre distances once the groups are apart; and the same
#    start gives the same answer every time, on the GPU too.
#  User intention (Andrew, 2026-11-14): "And I want it in there the things
#    we work with will get bigger".
# ============================================================================
from __future__ import annotations

import random

import torch

from warp2.train import geometric_k_means


def _plain(points, centres, worked=None):
    """Intention: plain k-means (Lloyd) by the same move rule and the same mean step - every item measured against every centre every round."""
    worked = {} if worked is None else worked
    worked["pairs"] = points.shape[0] * centres.shape[0]
    far = torch.cdist(points, centres, compute_mode="donot_use_mm_for_euclid_dist")
    owner = far.argmin(dim=1)
    while True:
        centres = geometric_k_means._means(points, owner, centres)
        far = torch.cdist(points, centres, compute_mode="donot_use_mm_for_euclid_dist")
        worked["pairs"] += points.shape[0] * centres.shape[0]
        own = far.gather(1, owner[:, None]).squeeze(1)
        best, nearest = far.min(dim=1)
        moved = best < own
        if not bool(moved.any()):
            return owner, centres
        owner = torch.where(moved, nearest, owner)


def _case(seed, clouds, each, places, spread, starts):
    """Intention: clouds of items and starting centres taken from the items, the same every run."""
    rng = random.Random(seed)
    middles = [[rng.uniform(-30, 30) for _ in range(places)] for _ in range(clouds)]
    rows = [[m + rng.gauss(0.0, spread) for m in middle] for middle in middles for _ in range(each)]
    points = torch.tensor(rows, dtype=torch.float64, device=torch.device("cuda" if torch.cuda.is_available() else "cpu"))
    pick = rng.sample(range(len(rows)), starts)
    return points, points[pick].clone()


def test_the_answer_is_plain_k_means_answer():
    for seed, clouds, each, places, spread, starts in (
            (1, 3, 50, 2, 1.0, 3), (2, 8, 40, 5, 2.0, 8), (3, 5, 60, 64, 1.0, 9),
            (4, 1, 200, 3, 1.0, 4), (5, 6, 30, 2, 8.0, 6), (6, 12, 25, 10, 1.5, 20)):
        points, start = _case(seed, clouds, each, places, spread, starts)
        owner, centres = geometric_k_means.settle(points, start)
        owner_plain, centres_plain = _plain(points, start)
        assert torch.equal(owner, owner_plain), seed
        assert torch.equal(centres, centres_plain), seed


def test_the_same_start_gives_the_same_answer_every_time():
    points, start = _case(11, 10, 300, 6, 1.5, 12)
    first = geometric_k_means.settle(points, start)
    for _ in range(3):
        again = geometric_k_means.settle(points, start)
        assert torch.equal(again[0], first[0]) and torch.equal(again[1], first[1])


def test_a_centre_left_holding_nothing_stays_where_it_was():
    points = torch.tensor([[0.0, 0.0], [0.1, 0.0], [0.0, 0.1], [10.0, 10.0]], dtype=torch.float64)
    start = torch.tensor([[0.0, 0.0], [10.0, 10.0], [500.0, 500.0]], dtype=torch.float64)
    owner, centres = geometric_k_means.settle(points, start)
    assert owner.tolist() == [0, 0, 0, 1]
    assert centres[2].tolist() == [500.0, 500.0]


def test_far_fewer_distances_are_worked_out_once_the_groups_are_apart(monkeypatch):
    points, start = _case(7, 16, 200, 8, 1.0, 16)
    worked = {"pairs": 0}
    apart, own = geometric_k_means._apart, geometric_k_means._own

    def counted_apart(a, b):
        """Intention: count every item-to-centre distance worked out (the centres among themselves are not items)."""
        if a.shape[0] != b.shape[0] or not torch.equal(a, b):
            worked["pairs"] += a.shape[0] * b.shape[0]
        return apart(a, b)

    def counted_own(p, c, o):
        """Intention: count each item's own distance too."""
        worked["pairs"] += p.shape[0]
        return own(p, c, o)

    monkeypatch.setattr(geometric_k_means, "_apart", counted_apart)
    monkeypatch.setattr(geometric_k_means, "_own", counted_own)
    owner, _centres = geometric_k_means.settle(points, start)
    plain = {}
    owner_plain, _ = _plain(points, start, plain)
    assert torch.equal(owner, owner_plain)
    # Intention: measured 2026-11-14 on this case - 83,714 distances against
    # plain k-means' 409,600 (a fifth); a third leaves room for the machine.
    assert worked["pairs"] * 3 < plain["pairs"], (worked["pairs"], plain["pairs"])
