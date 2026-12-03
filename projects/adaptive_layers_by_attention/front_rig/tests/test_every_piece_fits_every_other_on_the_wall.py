# Path: WARP3/projects/adaptive_layers_by_attention/front_rig/tests/test_every_piece_fits_every_other_on_the_wall.py
#
# Intention (BUILD_LOG 1370): the wall is only a wall if every grid takes every fixed
# front and every reader, at any picture size, and every circumstance changes the
# test pictures in the way its name says. Fails without the wall (no such modules).

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import torch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "src"))

from front_rig.wall import Conditions, WallFront, make_wall_front  # noqa: E402
from front_rig import wall_matrix, wall_run  # noqa: E402
from front_rig.wall_matrix import plan  # noqa: E402


def _choices(grid, fixed, reader):
    return dict(grid=grid, fixed=fixed, reader=reader, rings=6, spokes=16, spacing="even", views="eight", overlap=1.5,
                disc_points=8, scat_scales=2, scat_angles=4, scat_size=5, random_width=8, random_size=3,
                widths=[4, 8], flex_share=0.2, flex_hidden=8, flex_basis=4)


def test_every_grid_takes_every_fixed_front_and_every_reader_at_any_size():
    for grid in ("pixels", "circles"):
        for fixed in ("none", "scattering", "random"):
            for reader in ("conv", "rotated", "flex"):
                net = WallFront(_choices(grid, fixed, reader), 3, 10)
                for size in (32, 20, 48):
                    out = net(torch.rand(2, 3, size, size))
                    assert out.shape == (2, 10), (grid, fixed, reader, size)
                    assert torch.isfinite(out).all()


def test_the_two_reads_join_and_the_found_centre_moves():
    # Intention (BUILD_LOG 1371): pixels and circles read together answer at any size; a found centre is learned, not fixed.
    for centre in ("fixed", "predicted"):
        ch = dict(_choices("both", "none", "conv"), centre=centre, centre_width=4, centre_look=8)
        net = make_wall_front(ch, 3, 10)
        for size in (32, 20, 48):
            assert net(torch.rand(2, 3, size, size)).shape == (2, 10)
    found = make_wall_front(dict(_choices("both", "none", "conv"), centre="predicted", centre_width=4, centre_look=8), 3, 10)
    before = found.circles.centre(torch.rand(2, 3, 32, 32))
    assert torch.allclose(before, torch.zeros(2, 2))  # starts at the middle
    for p in found.circles.centre.parameters():
        p.data.add_(0.5)
    assert not torch.allclose(found.circles.centre(torch.rand(2, 3, 32, 32)), torch.zeros(2, 2))  # and can move


def test_the_gated_join_answers_with_both_reads_and_keeps_each_ones_answer():
    # Intention (BUILD_LOG 1372): the gated join is a proper distribution over classes and exposes each read's own answer.
    net = make_wall_front(dict(_choices("both", "none", "conv"), join="gated"), 3, 10)
    out = net(torch.rand(2, 3, 32, 32))
    assert out.shape == (2, 10)
    assert torch.isfinite(out).all()
    assert len(net.side_losses) == 2 and all(s.shape == (2, 10) for s in net.side_losses)


def test_each_circumstance_changes_the_pictures_as_named():
    torch.manual_seed(0)
    x = torch.rand(2, 3, 32, 32)
    c = Conditions(32, [32, 24, 48], 15.0, 0.25)
    assert c.apply("size32", x) is x
    assert c.apply("size24", x).shape[-1] == 24 and c.apply("size48", x).shape[-1] == 48
    assert torch.equal(c.apply("quarter_turn", x), torch.rot90(x, 1, dims=(-2, -1)))
    assert torch.equal(c.apply("shift", x), torch.roll(x, shifts=(8, 8), dims=(-2, -1)))
    turned = c.apply("turn15", x)
    assert turned.shape == x.shape and (turned - x).abs().mean() > 0.01
    assert c.names() == ["size32", "size24", "size48", "quarter_turn", "turn15", "shift"]


def test_the_plan_covers_every_combination_once_at_every_amount():
    names = [n for n, _ in plan()]
    assert len(names) == len(set(names)) == 2 * 3 * 3 * 4
    assert names[0].endswith("_all") and names[-1].endswith("_100")


def test_the_matrix_resumes_only_the_missing_repeat(tmp_path, monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(wall_run, "HERE", tmp_path / "front_rig")
    monkeypatch.setattr(wall_matrix, "plan", lambda: [("sample", [])])
    monkeypatch.setattr(wall_run, "FewData", lambda *args: SimpleNamespace(rows=20))
    calls = []

    def train(choices, data, conditions, seed, device):
        calls.append(seed)
        if seed == 9 and calls.count(seed) == 1:
            raise RuntimeError("interrupted before the repeat finished")
        return {"seed": seed, "rows": 20, "params": 10, "seconds": 1.0,
                "best_held": seed / 10, "under": dict.fromkeys(conditions.names(), seed / 10)}

    monkeypatch.setattr(wall_run, "train_once", train)
    with pytest.raises(RuntimeError, match="interrupted"):
        wall_run.main(["--id", "resume_sample"])
    saved = tmp_path / "runs" / "front_rig" / "resume_sample.json"
    original = json.loads(saved.read_text(encoding="utf-8"))
    assert [r["seed"] for r in original["repeats"]] == [7, 8]
    # The interrupted gated benchmark predates input metadata.
    legacy = {k: v for k, v in original.items() if k != "inputs"}
    wall_run.write_record(saved, legacy)
    with pytest.raises(ValueError, match="different run settings"):
        wall_run.main(["--id", "resume_sample", "--shift-share", "0.5"], resume=True)
    assert json.loads(saved.read_text(encoding="utf-8")) == legacy

    wall_matrix.main(["--id", "resume"])
    resumed = json.loads(saved.read_text(encoding="utf-8"))
    assert calls == [7, 8, 9, 9]
    assert resumed["repeats"][:2] == original["repeats"]
    assert [r["seed"] for r in resumed["repeats"]] == [7, 8, 9]
    assert resumed["under"]["quarter_turn"]["n"] == 3

    wall_matrix.main(["--id", "resume"])
    assert calls == [7, 8, 9, 9]
