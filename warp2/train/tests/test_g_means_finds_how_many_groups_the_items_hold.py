# WARP3/warp2/train/tests/test_g_means_finds_how_many_groups_the_items_hold.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_g_means_finds_how_many_groups_the_items_hold.py
#  Used by   : the test suite.
#  Uses      : warp2/train/g_means.py, warp2/train/anderson_darling.py,
#              warp2/train/centroid_cluster_training.py; torch;
#              (stdlib) math, random.
#  Description:
#    G-means finds the number of groups from the items: one normal-shaped
#    cloud stays one group, two, three or five well-apart clouds come back as
#    that many groups, each holding only its own cloud. The Anderson-Darling
#    statistic matches the paper's formula worked out by hand, and the
#    hidden-concept splitter makes as many hidden concepts as its outliers
#    hold.
#  User intention (Andrew, 2026-11-14): "add that to where we can use it" -
#    "yep g means can we use that".
# ============================================================================
from __future__ import annotations

import math
import random

import torch

from warp2.train import anderson_darling, g_means
from warp2.train.centroid_cluster_training import CentroidMapper, DataPoint, SubgroupSplitter


def _clouds(centres, each, spread, seed):
    """Intention: normal-shaped clouds around the given centres, the same every run; returns the items and which cloud each came from."""
    rng = random.Random(seed)
    items, came_from = [], []
    for which, centre in enumerate(centres):
        for _ in range(each):
            items.append([c + rng.gauss(0.0, spread) for c in centre])
            came_from.append(which)
    return items, came_from


def _pure(groups, came_from):
    """Intention: each group holds items of one cloud only, and each cloud is in one group only."""
    clouds_per_group = [{came_from[i] for i in group} for group in groups]
    return all(len(c) == 1 for c in clouds_per_group) and len({next(iter(c)) for c in clouds_per_group}) == len(groups)


def test_one_normal_cloud_stays_one_group():
    items, _ = _clouds([[0.0, 0.0, 0.0]], 300, 1.0, seed=1)
    assert g_means.groups_of(items) == [list(range(300))]


def test_well_apart_clouds_come_back_as_that_many_groups():
    for centres, seed in (([[0, 0], [12, 0]], 2),
                          ([[0, 0], [12, 0], [0, 12]], 3),
                          ([[0, 0], [12, 0], [0, 12], [12, 12], [-12, -12]], 4)):
        items, came_from = _clouds(centres, 60, 1.0, seed)
        groups = g_means.groups_of(items)
        assert len(groups) == len(centres)
        assert _pure(groups, came_from)
        assert sorted(i for g in groups for i in g) == list(range(len(items)))


def test_the_groups_come_back_in_the_same_order_every_time():
    items, _ = _clouds([[0, 0], [12, 0], [0, 12]], 40, 1.0, seed=5)
    first = g_means.groups_of(items)
    assert first == g_means.groups_of(items)
    assert [g[0] for g in first] == sorted(g[0] for g in first)


def test_too_few_items_or_items_that_do_not_spread_stay_whole():
    assert g_means.groups_of([]) == []
    assert g_means.groups_of([[0.0, 1.0], [9.0, 9.0], [50.0, -3.0]]) == [[0, 1, 2]]
    assert g_means.groups_of([[2.0, 2.0]] * 10) == [list(range(10))]


def test_items_of_different_lengths_are_measured_over_the_places_all_have():
    items, came_from = _clouds([[0, 0], [12, 0]], 50, 1.0, seed=6)
    items = [v + [99.0] * (i % 3) for i, v in enumerate(items)]
    groups = g_means.groups_of(items)
    assert len(groups) == 2 and _pure(groups, came_from)


def test_the_statistic_is_the_papers_formula():
    rng = random.Random(7)
    values = [rng.gauss(3.0, 2.0) for _ in range(50)]
    x = sorted(values)
    n = len(x)
    mean = sum(x) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in x) / (n - 1))
    cdf = [0.5 * (1 + math.erf((v - mean) / sd / math.sqrt(2))) for v in x]
    a2 = -n - sum((2 * i - 1) * (math.log(cdf[i - 1]) + math.log(1 - cdf[n - i])) for i in range(1, n + 1)) / n
    by_hand = a2 * (1 + 4 / n - 25 / n ** 2)
    assert math.isclose(anderson_darling.statistic(torch.tensor(values, dtype=torch.float64)), by_hand, rel_tol=1e-9)


def test_the_fewest_values_tested_comes_from_the_correction_formula():
    n = anderson_darling.SMALLEST_TESTED
    assert 1 + 4 / n - 25 / n ** 2 > 0 >= 1 + 4 / (n - 1) - 25 / (n - 1) ** 2


def test_two_bumps_do_not_look_normal_and_one_does():
    rng = random.Random(8)
    one = torch.tensor([rng.gauss(0.0, 1.0) for _ in range(400)])
    two = torch.tensor([rng.gauss(-6.0, 1.0) for _ in range(200)] + [rng.gauss(6.0, 1.0) for _ in range(200)])
    assert anderson_darling.looks_normal(one)
    assert not anderson_darling.looks_normal(two)


def test_the_splitter_makes_as_many_hidden_concepts_as_its_outliers_hold():
    rng = random.Random(9)
    core = [DataPoint(id=f"c{i}", label="cup", features=[rng.gauss(0.0, 0.3), rng.gauss(0.0, 0.3)], certainty=0.9)
            for i in range(100)]
    core[0].is_exemplar = True
    items, came_from = _clouds([[10, 0], [0, 10], [-10, 0]], 30, 0.5, seed=10)
    far = [DataPoint(id=f"o{i}", label="cup", features=v, certainty=0.5) for i, v in enumerate(items)]
    points = core + far
    CentroidMapper.map_distances(points, [0.0, 0.0])
    main, subgroups = SubgroupSplitter(main_radius_percentile=0.525).split(points, [0.0, 0.0], label="cup")
    assert set(p.id for p in main) == set(p.id for p in core)
    assert len(subgroups) == 3
    for members in subgroups.values():
        assert len({came_from[int(p.id[1:])] for p in members}) == 1
