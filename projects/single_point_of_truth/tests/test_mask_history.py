"""Every measured rung keeps its masks beside its model snapshot."""
from __future__ import annotations

import numpy as np

from spot.config import SpotConfig
from spot import model
from spot import motion
from spot import scene
from spot import train


def test_write_viz_preserves_a_compact_mask_archive(tmp_path):
    cfg = SpotConfig(
        image_size=16,
        aug_context_canvas_multiplier=4,
        n_nodes=1,
        batch_size=1)
    net = model.build(cfg)
    row = {
        "step": 147,
        "edges": 1,
        "vertices": 2,
        "figure_index": 0, "seed_index": 0,
    }
    train._write_viz(
        net, cfg, "segment", "triangle", "cpu", tmp_path, row)

    path = tmp_path / "masks" / "step_000000147.npz"
    assert path.is_file()
    with np.load(path) as saved:
        assert int(saved["step"][0]) == 147
        assert int(saved["scene_version"][0]) == cfg.scene_version
        for tag in ("training", "test"):
            score = saved[tag + "_score"]
            target = saved[tag + "_zones"]
            assert score.shape == target.shape
            assert score.dtype == np.float16
            assert target.dtype == np.uint8
        _c, expected_z, expected_motion = scene.render(
            cfg, "segment", 146 * train.COUNTER_STRIDE, "pos",
            partner="triangle")
        assert np.array_equal(saved["training_zones"], expected_z)

    import json
    live = json.loads((tmp_path / "viz.json").read_text(encoding="utf-8"))
    assert live["phase"] == "measured"
    assert live["training_motion"]["sample_step"] == 146
    assert live["training_motion"]["scale_fraction"] == \
        live["training_motion"]["size_fraction"]
    assert live["test_motion"]["sample_count"] == 9
    assert live["test_motion"]["figure"]
    assert live["test_motion"]["material_scale"] in (
        "coarse", "medium", "fine")
    assert live["complexity_position"] == 1
    # THE ROSTER LENGTH IS READ, NOT WRITTEN DOWN. Hardcoding 6 here made this
    # fail the moment circle and sphere were trained — for the wrong reason,
    # since the property being tested is that the count MATCHES the roster.
    from spot.solids import TRAIN_FIGURES
    assert live["complexity_count"] == len(TRAIN_FIGURES)
    assert live["next_truth"] == "triangle"
    top, left, side = motion.geometry_of(
        cfg, "segment", expected_motion)
    assert (live["training_motion"]["top_px"],
            live["training_motion"]["left_px"],
            live["training_motion"]["side_px"]) == (top, left, side)
    assert [m["name"] for m in live["training_mixes"]] == [
        "positive figure",
        "negative figure",
        "negative material — coarse",
        "negative material — medium",
        "negative material — fine",
        "negative void",
    ]
    assert all(len(f["zone_thumbs"]) == len(f["thumbs"])
               for f in live["fields"])

    from spot import gui
    history = gui._history_records(tmp_path, live)
    assert [item["step"] for item in history] == [147]
    assert history[0]["training_score"]
    assert history[0]["test_zones"]
