# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_gpu_shortcut_parity.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_gpu_shortcut_parity.py
#  Used by   : pytest.
#  Uses      : torch, numpy; spot/{config,truth,pool,gpu_noise,gpu_compose}.
#  Description:
#    THE GPU PATH INHERITS NOTHING. It re-earns every guarantee.
#
#    The torch canvases are NOT byte-identical to the numpy ones and never
#    could be — different interpolation, different FFT, different RNG. So none
#    of the work that made the numpy path trustworthy transfers by assumption.
#    Every guarantee this project bought is a statement about the DISTRIBUTION,
#    and each one is re-measured here against the GPU builder:
#
#      smoothness cannot find the picture      (cost two runs when it could)
#      no photometric statistic identifies the truth
#                                              (hue spread was AUC 0.768)
#      every family stays reachable            (a missing family is its own tell)
#      plain white appears on POSITIVE backgrounds at the same rate as negative
#                                              (or "white background" is a label)
#      negatives are sometimes real photographs
#                                              (or "contains an image" answers it)
#      batches replay exactly on this device
#
#    Measured on CPU torch, which is bit-reproducible across machines. The CUDA
#    path runs the same code; what CUDA does not promise is identical bits on a
#    different GPU or driver, which is the documented cost of the port.
#  User intention (Andrew 2026-07-25): chose the GPU port. The speed is worth
#    nothing if it quietly reopens a shortcut that took three passes to close.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from spot.config import SpotConfig            # noqa: E402
from spot.noise import FAMILIES               # noqa: E402
from spot.truth import load_truth             # noqa: E402
from spot import pool as _pool                # noqa: E402
from spot import gpu_compose as G             # noqa: E402
from spot.gpu_noise import void as gvoid, make_gen   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEV = "cpu"
WIN = 11


def _auc(a, b):
    x = np.concatenate([a, b])
    y = np.concatenate([np.ones(len(a)), np.zeros(len(b))])
    r = np.argsort(np.argsort(x)) + 1.0
    n1, n0 = len(a), len(b)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _smooth(p):
    p = p.numpy() if hasattr(p, "numpy") else p
    h = float(np.corrcoef(p[:, :, :-1].ravel(), p[:, :, 1:].ravel())[0, 1])
    return 0.0 if np.isnan(h) else h


@pytest.fixture(scope="module")
def truth_t():
    cfg = SpotConfig()
    p = sorted((ROOT / "truth").glob("t*.png"))[0]
    return torch.from_numpy(load_truth(p, cfg.image_size, cfg.channels)["array"])


@pytest.fixture(scope="module")
def pool_t():
    cfg = SpotConfig()
    return [torch.from_numpy(a) for a in _pool.load_pool(cfg)]


def test_smoothness_cannot_find_the_picture(truth_t):
    """The guard that two runs were lost to. Same bound as the numpy path."""
    cfg = SpotConfig()
    vals = []
    for seed in (1, 2, 3):
        on, off = [], []
        rng = np.random.default_rng(seed)
        for i in range(seed * 1000, seed * 1000 + 30):
            c, m = G.positive(cfg, truth_t, i, DEV)
            H, W = m.shape
            for _ in range(70):
                y = int(rng.integers(0, H - WIN)); x = int(rng.integers(0, W - WIN))
                cov = float(m[y:y + WIN, x:x + WIN].mean())
                patch = c[:, y:y + WIN, x:x + WIN]
                if cov > 0.99:
                    on.append(_smooth(patch))
                elif cov < 0.01:
                    off.append(_smooth(patch))
        vals.append(_auc(np.array(on), np.array(off)))
    mean = float(np.mean(vals))
    assert 0.30 < mean < 0.65, (
        f"GPU path: smoothness separates picture from background at {mean:.3f} "
        f"(seeds {['%.3f' % v for v in vals]})")


def test_no_photometric_statistic_identifies_the_truth(truth_t, pool_t):
    """Truth vs another photograph, on-image windows only. Started at 0.768 on
    hue spread in the numpy path; the port must not give it back."""
    cfg = SpotConfig()

    def stats(p):
        p = p.numpy()
        return [_smooth(p), float(p.std()),
                float(np.ptp(p.mean(axis=(1, 2)))),
                float(np.abs(np.diff(p, axis=2)).mean()),
                float(np.mean(p.max(axis=0) - p.min(axis=0)))]

    def on_image(c, m, rng, want=14):
        H, W = m.shape
        out = []
        for _ in range(want * 8):
            if len(out) >= want:
                break
            y = int(rng.integers(0, H - WIN)); x = int(rng.integers(0, W - WIN))
            if float(m[y:y + WIN, x:x + WIN].mean()) > 0.99:
                out.append(stats(c[:, y:y + WIN, x:x + WIN]))
        return out

    truth, other = [], []
    rng = np.random.default_rng(5)
    for i in range(160):
        c, m = G.positive(cfg, truth_t, i, DEV)
        truth += on_image(c, m, rng)
        if G.negative_kind(cfg, i, DEV, pool=pool_t) != "image":
            continue
        gw = make_gen(cfg, i, "neg-which", DEV)
        base = pool_t[int(torch.randint(0, len(pool_t), (1,), generator=gw, device=DEV))]
        a, s, dx, dy, fl, ts, tc = G._pick(cfg, i, "neg-img", DEV)
        p, al = G.affine_expand(base, a, s, dx, dy, fl, DEV)
        p = G._to_targets(p, al, ts, tc)
        cc, mm = G._embed(cfg, p, al, i, "neg-img", DEV, source=base)
        other += on_image(cc, mm, rng)

    truth, other = np.array(truth), np.array(other)
    assert len(truth) > 150 and len(other) > 150, (len(truth), len(other))
    names = ("neighbour correlation", "local contrast", "hue spread",
             "edge energy", "chroma")
    bad = [f"{nm} {_auc(truth[:, j], other[:, j]):.3f}"
           for j, nm in enumerate(names)
           if not 0.30 < _auc(truth[:, j], other[:, j]) < 0.70]
    assert not bad, "a photometric statistic identifies the truth: " + "; ".join(bad)


def test_every_family_stays_reachable():
    cfg = SpotConfig()
    seen = set()
    for i in range(500):
        seen.update(gvoid(cfg, i, "neg", (3, 32, 32), DEV)[1])
    missing = set(FAMILIES) - seen
    assert not missing, f"unreachable on the GPU path: {sorted(missing)}"


def test_white_backgrounds_appear_on_positives_at_the_same_rate():
    """If plain white showed up only under negatives it would be a perfect
    label. Both sides draw from one call, so the rates must match."""
    cfg = SpotConfig()
    pos = sum(1 for i in range(900)
              if gvoid(cfg, i, "pos-bg", (3, 32, 32), DEV)[1] == ["white_plain"])
    neg = sum(1 for i in range(900)
              if gvoid(cfg, i, "neg", (3, 32, 32), DEV)[1] == ["white_plain"])
    assert abs(pos - neg) / 900 < 0.05, f"white rate differs: pos {pos} neg {neg}"


def test_negatives_are_sometimes_real_photographs(pool_t):
    cfg = SpotConfig()
    kinds = [G.negative_kind(cfg, i, DEV, pool=pool_t) for i in range(1200)]
    share = kinds.count("image") / len(kinds)
    assert 0.05 < share < 0.95, f"image negatives at {share:.1%}"
    assert kinds.count("white_plain") / len(kinds) > 0.02
    assert kinds.count("mixed_void") / len(kinds) > 0.20


def test_image_negatives_are_negative_everywhere(pool_t):
    """Another photograph is not the truth, so no pixel of it is a positive."""
    cfg = SpotConfig()
    seen = False
    for i in range(300):
        if G.negative_kind(cfg, i, DEV, pool=pool_t) != "image":
            continue
        seen = True
        _c, m = G.negative(cfg, i, DEV, pool=pool_t)
        assert float(m.abs().sum()) == 0.0
    assert seen


def test_batches_replay_and_differ(truth_t, pool_t):
    cfg = SpotConfig()
    a = G.batch(cfg, truth_t, 0, 3, DEV, pool=pool_t)
    b = G.batch(cfg, truth_t, 0, 3, DEV, pool=pool_t)
    c = G.batch(cfg, truth_t, 100003, 3, DEV, pool=pool_t)
    assert torch.equal(a[0], b[0]) and torch.equal(a[1], b[1]), "not replayable"
    assert not torch.equal(a[0], c[0]), "different step gave the same canvases"
    assert len({t.numpy().tobytes() for t in a[0]}) == 6, "a canvas repeated"


def test_targets_are_plus_minus_one_and_positives_have_a_footprint(truth_t, pool_t):
    cfg = SpotConfig()
    x, t = G.batch(cfg, truth_t, 7 * 100003, 3, DEV, pool=pool_t)
    assert x.shape[0] == t.shape[0] == 6
    assert sorted(set(t.unique().tolist())) == [-1.0, 1.0]
    for i in range(3):
        assert float((t[i] > 0).float().mean()) > 0.005, "positive has no footprint"
    for i in range(3, 6):
        assert float((t[i] > 0).sum()) == 0.0, "negative marked positive pixels"


def test_building_a_batch_never_reads_a_value_off_the_device(truth_t, pool_t):
    """THE PERFORMANCE GUARD, and the one that would have caught the regression.

    `float(tensor)` and `tensor.item()` are synchronisation points: on CUDA
    they block until everything queued ahead has finished. The first GPU port
    did seventeen of them per canvas — the angle, scale, shift, flip, both
    photometric targets, the embed scale, each family's parameters, the colour
    cast — roughly two thousand stalls per batch at batch 64. It measured
    SLOWER than the numpy path it was meant to replace (b8: 30.2s -> 62.1s).

    None of it was visible on this machine, because on CPU a read-back is free.
    So the guard cannot be a timing test — it has to COUNT the read-backs, and
    that works identically with or without a GPU.
    """
    cfg = SpotConfig()
    calls = {"n": 0}
    real_item = torch.Tensor.item
    real_float = torch.Tensor.__float__

    def counting_item(self, *a, **k):
        calls["n"] += 1
        return real_item(self, *a, **k)

    def counting_float(self, *a, **k):
        calls["n"] += 1
        return real_float(self, *a, **k)

    torch.Tensor.item = counting_item
    torch.Tensor.__float__ = counting_float
    try:
        G.batch(cfg, truth_t, 11 * 100003, 4, DEV, pool=pool_t)
    finally:
        torch.Tensor.item = real_item
        torch.Tensor.__float__ = real_float

    assert calls["n"] == 0, (
        f"{calls['n']} device read-backs while building one batch of 4 — each "
        "is a full GPU stall. Draw scalars from host_gen instead.")
