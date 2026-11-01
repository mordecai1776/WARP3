# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_scene_shortcut.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_scene_shortcut.py
#  Used by   : pytest.
#  Uses      : numpy; spot/{config,cutouts,scene,zones}.
#  Description:
#    THE GUARD THAT SAVED THIS PROJECT TWICE, carried over to the new scene.
#
#    Three times a cheap statistic answered the training objective without
#    touching the picture: spatial smoothness at AUC 0.705, colourfulness at
#    0.768, and "does this region contain natural image content" while every
#    negative was noise. Each cost a run. The scene changed completely — three
#    zones, real silhouettes, material tiles — so none of that work carries
#    over by assumption and it is re-measured here against the new builder.
#
#    The bar is different now and STRICTER. It is no longer enough that
#    smoothness cannot separate the object from the void: the object also has
#    to be indistinguishable from the MATERIAL it sits on by any cheap
#    statistic, because material is the negative that matters. If a model can
#    find the object by "this bit is busier than the surface", the two metrics
#    measure that instead of recognition.
#  User intention (Andrew 2026-07-25): "clean out the program" — the guards go
#    with the code they guard, not into the retired pile with the rest.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from spot.config import SpotConfig
from spot.cutouts import load_cutouts, load_materials
from spot import scene as scene_mod
from spot import zones as zones_mod

ROOT = Path(__file__).resolve().parent.parent
WIN = 11


@pytest.fixture(scope="module")
def parts():
    cfg = SpotConfig()
    cuts = load_cutouts(cfg.image_size, cfg.channels)
    mats = load_materials(cfg.image_size * cfg.aug_context_canvas_multiplier,
                          cfg.channels)
    if not cuts or not mats:
        pytest.skip("cutouts/materials not fetched")
    return cfg, cuts, mats


def _stats(p):
    h = float(np.corrcoef(p[:, :, :-1].ravel(), p[:, :, 1:].ravel())[0, 1])
    return [0.0 if np.isnan(h) else h, float(p.std()),
            float(np.abs(np.diff(p, axis=2)).mean()),
            float(np.mean(p.max(axis=0) - p.min(axis=0)))]


def _windows(cfg, cuts, mats, n=90):
    """Cheap statistics for windows lying wholly in each zone.

    The LABEL zone is only a few percent of a frame, and an 11x11 window has to
    land entirely inside it, so a naive sample yields a couple of dozen
    windows — too few to distinguish a real tell from sampling noise. Sampling
    is biased toward the object's own pixels for that reason; the statistic
    being compared is unaffected by where the windows came from.
    """
    rng = np.random.default_rng(7)
    per = {scene_mod.LABEL: [], scene_mod.MATERIAL: [], scene_mod.VOID: []}
    img, sil, _ = cuts[0]
    for i in range(n):
        c, z = scene_mod.build(cfg, img, sil, mats, i, "guard")
        H, W = z.shape
        ys, xs = np.where(z == scene_mod.LABEL)
        cand = []
        if len(ys):                       # aim inside the object, then anywhere
            k = rng.integers(0, len(ys), size=90)
            cand += [(int(ys[i]) - WIN // 2, int(xs[i]) - WIN // 2) for i in k]
        cand += [(int(rng.integers(0, H - WIN)), int(rng.integers(0, W - WIN)))
                 for _ in range(90)]
        for y, x in cand:
            y = max(0, min(H - WIN, y)); x = max(0, min(W - WIN, x))
            blk = z[y:y + WIN, x:x + WIN]
            u = np.unique(blk)
            if len(u) != 1:                      # straddles a boundary
                continue
            per[int(u[0])].append(_stats(c[:, y:y + WIN, x:x + WIN]))
    return {k: np.array(v) for k, v in per.items() if v}


def test_no_cheap_statistic_separates_object_from_material(parts):
    """THE STRICTER BAR. Material is the negative that matters: if 'this bit is
    busier than the surface' finds the object, the metrics measure texture."""
    cfg, cuts, mats = parts
    w = _windows(cfg, cuts, mats)
    lab, mat = w.get(scene_mod.LABEL), w.get(scene_mod.MATERIAL)
    assert lab is not None and mat is not None, list(w)
    assert len(lab) > 150 and len(mat) > 150, (len(lab), len(mat))

    names = ("neighbour correlation", "local contrast", "edge energy", "chroma")
    bad = []
    for j, nm in enumerate(names):
        a = zones_mod.auc(lab[:, j], mat[:, j])
        if not 0.25 < a < 0.75:
            bad.append(f"{nm} AUC {a:.3f}")
    assert not bad, ("a cheap statistic separates the object from the material "
                     "it sits on: " + "; ".join(bad))


def test_every_scene_has_all_three_zones(parts):
    """A zone that vanishes turns the three-way measurement silently two-way."""
    cfg, cuts, mats = parts
    img, sil, _ = cuts[0]
    for i in range(30):
        _c, z = scene_mod.build(cfg, img, sil, mats, i, "zones")
        for zone in (scene_mod.VOID, scene_mod.MATERIAL, scene_mod.LABEL):
            assert float((z == zone).mean()) > 0.002, f"zone {zone} missing at {i}"


def test_target_marks_only_the_object(parts):
    """The whole reason for cutouts: the target is the silhouette, not a box.
    Material must be -1 — it is a surface, not truth."""
    cfg, cuts, mats = parts
    img, sil, _ = cuts[0]
    for i in range(12):
        _c, z = scene_mod.build(cfg, img, sil, mats, i, "tgt")
        t = scene_mod.target_map(z)
        assert np.array_equal((t > 0), (z == scene_mod.LABEL))
        assert float(t[z == scene_mod.MATERIAL].max()) < 0, "material marked truth"


def test_scenes_replay_and_differ(parts):
    cfg, cuts, mats = parts
    img, sil, _ = cuts[0]
    a = scene_mod.build(cfg, img, sil, mats, 3, "r")
    b = scene_mod.build(cfg, img, sil, mats, 3, "r")
    c = scene_mod.build(cfg, img, sil, mats, 4, "r")
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])
    assert not np.array_equal(a[0], c[0])


def test_material_appears_ONLY_in_the_test_scene(parts):
    """PINNED, because it was reversed twice.

    TRAINING is the cutout in the random void and nothing else. The MATERIAL
    belongs to the test scene alone. Getting this backwards is invisible in the
    numbers — the run trains happily either way — and only shows up by looking
    at a picture, which is a bad way to find out.
    """
    from spot.train import _build_batch
    cfg, cuts, mats = parts
    ti, tm, _n = cuts[0]
    others = cuts[1:]
    for step in range(4):
        _x, z = _build_batch(cfg, (ti, tm), others, mats, step, 3)
        assert not (z == scene_mod.MATERIAL).any(), (
            "a material tile is in the TRAINING batch — training is the cutout "
            "in the void, the material is the test's alone")
        assert (z == scene_mod.LABEL).any(), "no object in the positives"

    # and the test scene MUST have one
    img, sil, _ = cuts[0]
    _c, tz = scene_mod.build(cfg, img, sil, mats, 0, "test",
                             fixed_material=mats[0])
    assert (tz == scene_mod.MATERIAL).any(), "the test scene has no material"
    assert (tz == scene_mod.LABEL).any(), "the test scene has no object"


def test_a_resumed_config_still_reports_its_metrics(parts, tmp_path):
    """A config already at the rung must still be MEASURED.

    train() returned early when the checkpoint was already deep enough, so on a
    resume it wrote a row carrying only a step number — no truth, no metrics —
    which reads in the rung report as a row of zeros. On the first resume that
    was 8 of 10 rows, and zeros are indistinguishable from a model that learned
    nothing.
    """
    import pytest
    torch = pytest.importorskip("torch")
    from dataclasses import replace
    from spot.train import train
    cfg, _cuts, _mats = parts
    c = replace(cfg, n_nodes=1, batch_size=1, norm="none", init_gain=1.0)
    first = train(c, tmp_path / "cfg", steps=3, replica=0)
    assert first.get("mem_finds_image") is not None
    again = train(c, tmp_path / "cfg", steps=3, replica=0)   # already at target
    assert again.get("note") == "already at target"
    assert again.get("truth") == first.get("truth")
    for k in ("mem_finds_image", "test_finds_image", "mem_label_score",
              "mem_void_score"):
        assert again.get(k) is not None, f"{k} missing on a resumed config"
