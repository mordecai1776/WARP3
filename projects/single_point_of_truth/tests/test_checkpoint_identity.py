from __future__ import annotations

from spot.config import SpotConfig
from spot.train import _checkpoint_matches


def test_checkpoint_identity_includes_the_truth_and_partner():
    cfg = SpotConfig()
    state = {
        "config_sha256": cfg.sha256(),
        "truth": "cube",
        "partner": "octahedron",
    }
    assert _checkpoint_matches(state, cfg, "cube", "octahedron")
    assert not _checkpoint_matches(state, cfg, "segment", "triangle")
    assert not _checkpoint_matches(state, cfg, "cube", "triangle")


def test_legacy_checkpoint_without_figure_identity_cannot_resume():
    cfg = SpotConfig()
    assert not _checkpoint_matches(
        {"config_sha256": cfg.sha256()}, cfg, "cube", "octahedron")
