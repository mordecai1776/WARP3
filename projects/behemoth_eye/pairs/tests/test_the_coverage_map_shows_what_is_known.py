# WARP3/projects/behemoth_eye/pairs/tests/test_the_coverage_map_shows_what_is_known.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_the_coverage_map_shows_what_is_known.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/pairs/coverage_map.py; pairs/pop_pair.py, pairs/fronts.py (a real pair); torch.
#  Description:
#    The coverage map reads binary nodes right: a row every node is sure about counts as known, a row they are all
#    undecided on comes first in least_known, regions and their shares come from the sides, and a real concept
#    pair can be mapped on both its sides.
#  User intention (Andrew, 2026-12-06 01:18-01:23): "know what we don't know"; "As long as we can cover all the
#    spaces, we're good."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.coverage_map import CoverageMap, NodeAnswers, pair_map  # noqa: E402


def _map(rows: list) -> CoverageMap:
    """Intention: a map from a hand-made table of node answers."""
    return CoverageMap(NodeAnswers(torch.tensor(rows, dtype=torch.float32), [(0, i) for i in range(len(rows[0]))]))


def test_a_sure_row_is_known_and_an_undecided_row_comes_first():
    """Intention: all nodes near one side is known; all near zero is the least known row."""
    coverage = _map([[0.99, -0.98], [0.01, -0.02], [0.9, 0.95]])
    assert coverage.least_known()[0] == 1
    assert 0.6 < coverage.known() < 0.7


def test_regions_and_their_shares_come_from_the_sides():
    """Intention: rows on the same side of every node share a region; the shares add to one."""
    coverage = _map([[0.5, 0.5], [0.6, 0.4], [-0.5, 0.5]])
    assert len(coverage.regions.shares) == 2
    assert abs(sum(coverage.regions.shares.values()) - 1.0) < 1e-9
    assert coverage.regions.share_of_row(0) > coverage.regions.share_of_row(2)


def test_equally_sure_rows_put_the_thinner_region_first():
    """Intention: where sureness is the same, the rarer part of the space is explored first."""
    coverage = _map([[0.5, 0.5], [0.5, 0.5], [-0.5, 0.5]])
    assert coverage.least_known()[0] == 2


def test_no_nodes_means_nothing_known():
    """Intention: a network with no active node knows nothing about any row."""
    coverage = CoverageMap(NodeAnswers(torch.zeros(3, 0), []))
    assert coverage.known() == 0.0 and coverage.summary()["nodes"] == 0


def test_a_real_pair_is_mapped_on_both_sides():
    """Intention: the map reads a real concept pair's two networks the way their own forward does."""
    from behemoth_eye.pairs.fronts import VECTOR
    from behemoth_eye.pairs.pop_pair import PopPair
    pair = PopPair("concept:map", ["is", "is not"], VECTOR, "cpu", width=8)
    maps = pair_map(pair, torch.randn(6, 8))
    for side in ("normal", "inverse"):
        line = maps[side].summary()
        assert line["rows"] == 6 and line["nodes"] >= 1 and 0.0 <= line["known"] <= 1.0
        assert len(maps[side].least_known()) == 6
