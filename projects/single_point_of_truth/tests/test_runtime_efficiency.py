from dataclasses import replace

from spot.config import SpotConfig
from spot import train


def test_untrained_baseline_is_shared_across_batch_sizes_only():
    cfg = SpotConfig()
    assert train._baseline_key(cfg, "cube") == train._baseline_key(
        replace(cfg, batch_size=4), "cube")
    assert train._baseline_key(cfg, "cube") != train._baseline_key(
        replace(cfg, n_nodes=2), "cube")
    assert train._baseline_key(cfg, "cube") != train._baseline_key(
        cfg, "octahedron")


def test_equal_depth_means_equal_examples_not_equal_optimizer_updates():
    target = 100
    assert sum(min(1, target - s) for s in range(0, target, 1)) == target
    assert sum(min(4, target - s) for s in range(0, target, 4)) == target
    assert len(range(0, target, 4)) == 25
