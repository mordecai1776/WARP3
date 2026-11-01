# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/gpu_compose.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/gpu_compose.py
#  Used by   : train.py (via the batch source), tests.
#  Uses      : torch; spot/gpu_noise.py.
#  Description:
#    A WHOLE BATCH, BUILT ON THE DEVICE. The torch counterpart of
#    spot/compose.py — positives, negatives and their per-pixel targets, never
#    touching the CPU and never crossing the bus.
#
#    WHAT IT MIRRORS, deliberately, from the numpy path:
#      - the truth is rotated into an EXPANDED box so no angle clips a corner,
#        and the footprint is the rotated quadrilateral, not a bounding box
#      - contrast and chroma are normalised to a TARGET drawn from one shared
#        distribution, measured over the picture's own pixels only, so no
#        photometric statistic identifies the truth (this is what closed a
#        0.768 AUC hue tell)
#      - a negative is a mixed void, plain white noise, or a REAL photograph
#        that is not the truth, augmented and embedded exactly as a positive is
#      - every draw is counter-seeded, so a batch replays on this device
#
#    WHAT IT DOES NOT PROMISE. Byte-identity with the numpy path. Different
#    interpolation, different FFT, different RNG — the canvases are different
#    pictures drawn from the same described distribution. Every guarantee this
#    project has bought is a statement about that DISTRIBUTION, so those
#    statements are re-measured here rather than inherited.
#  User intention (Andrew 2026-07-25): the GPU sat idle while the CPU spent
#    ~11 ms per canvas. The work belongs where the compute is.
# ============================================================================
from __future__ import annotations

import math

import torch
import torch.nn.functional as F

from spot.gpu_noise import host_gen, make_gen, void


def _rand(g, device=None):
    """One host draw. `g` is a numpy Generator, NOT a device one.

    Reading a scalar off the GPU (`float(torch.rand(..., device='cuda'))`)
    blocks until the queue drains. The first version of this file did that
    twelve times per canvas and the "GPU" path measured SLOWER than numpy on
    Andrew's card — b8 went 30.2s to 62.1s. Decisions live on the host now;
    only the big arrays go to the device."""
    return float(g.random())


def _expanded_size(size: int) -> int:
    d = int(math.ceil(size * math.sqrt(2.0))) + 1
    return d + (d % 2)


def affine_expand(img, angle_deg, scale, dx, dy, flip, device):
    """Rotate/scale/shift into a BIGGER box so nothing is cut off.

    Returns (patch, alpha). alpha is 1 inside the rotated picture and 0
    outside, so the caller can paste the real shape and mark the footprint as
    the rotated quadrilateral — a bounding rectangle would label background
    the model was never shown as truth.
    """
    c, h, w = img.shape
    d = _expanded_size(max(h, w))
    src = img.unsqueeze(0)
    if flip:
        src = torch.flip(src, dims=[3])
    rad = math.radians(angle_deg)
    cos, sin = math.cos(rad) / scale, math.sin(rad) / scale
    # grid_sample maps output coords -> input coords in [-1,1]
    theta = torch.tensor([[[cos * d / w, sin * d / h, -2.0 * dx / w],
                           [-sin * d / w, cos * d / h, -2.0 * dy / h]]],
                         device=device, dtype=torch.float32)
    grid = F.affine_grid(theta, (1, c, d, d), align_corners=False)
    patch = F.grid_sample(src, grid, mode="bilinear", padding_mode="zeros",
                          align_corners=False)[0]
    ones = torch.ones((1, 1, h, w), device=device)
    alpha = F.grid_sample(ones, grid, mode="nearest", padding_mode="zeros",
                          align_corners=False)[0, 0]
    return patch, alpha


def _to_targets(patch, alpha, target_std, target_chroma):
    """Normalise contrast and chroma to shared targets, measured ONLY on the
    picture's own pixels. Measuring over the rotation padding would measure the
    padding; normalising against the SOURCE level would be stale the moment
    anything ran before it (that mistake made colour worse, 0.599 -> 0.721)."""
    # ALL ON DEVICE. The obvious way to write this reads std, mean and chroma
    # back as Python floats — three stalls per canvas, six thousand per batch
    # at batch 64. Keeping the factors as tensors and clamping with tensor ops
    # means the whole normalisation stays a queued kernel sequence.
    m3 = (alpha > 0.5).unsqueeze(0)                       # [1,H,W] broadcast
    n = m3.sum().clamp_min(1)
    mean = (patch * m3).sum() / (n * patch.shape[0])
    var = (((patch - mean) ** 2) * m3).sum() / (n * patch.shape[0])
    std = var.clamp_min(1e-8).sqrt()
    patch = mean + (target_std / std).clamp(0.05, 6.0) * (patch - mean)

    chroma = (((patch.amax(dim=0) - patch.amin(dim=0)) * m3[0]).sum()
              / n).clamp_min(1e-4)
    lum = patch.mean(dim=0, keepdim=True)
    patch = lum + (target_chroma / chroma).clamp(0.05, 6.0) * (patch - lum)
    return torch.clamp(patch, -1.0, 1.0)


def _embed(cfg, patch, alpha, counter, stream, device, source=None):
    """Float the patch at a random scale and position inside a bigger void."""
    c = patch.shape[0]
    H = W = cfg.image_size * max(1, int(cfg.aug_context_canvas_multiplier))
    g = host_gen(cfg, counter, stream + "-embed")
    lo = float(getattr(cfg, "aug_context_min_scale", 0.25))
    hi = float(getattr(cfg, "aug_context_max_scale", 0.75))
    frac = lo + _rand(g, device) * (hi - lo)
    ph = pw = max(8, int(round(H * frac)))

    p = F.interpolate(patch.unsqueeze(0), size=(ph, pw), mode="bilinear",
                      align_corners=False)[0]
    a = F.interpolate(alpha.view(1, 1, *alpha.shape), size=(ph, pw),
                      mode="bilinear", align_corners=False)[0, 0]

    canvas, _f = void(cfg, counter, stream + "-bg", (c, H, W), device, source=source)
    top = int(g.integers(0, max(1, H - ph + 1)))
    left = int(g.integers(0, max(1, W - pw + 1)))

    mask = torch.zeros((H, W), device=device)
    mask[top:top + ph, left:left + pw] = a
    region = canvas[:, top:top + ph, left:left + pw]
    canvas[:, top:top + ph, left:left + pw] = p * a + region * (1.0 - a)
    return canvas, (mask > 0.5).to(torch.float32)


def _pick(cfg, counter, stream, device):
    """One augment: continuous angle over the full turn, scale/shift/flip, and
    TARGET contrast and chroma (not multipliers — see _to_targets)."""
    g = host_gen(cfg, counter, stream + "-pick")
    deg = float(getattr(cfg, "aug_rotation_degrees", 180.0))
    angle = (_rand(g, device) * 2 - 1) * deg
    scale = 0.7 + _rand(g, device) * 0.6
    shift = cfg.image_size * 0.10
    dx = (_rand(g, device) * 2 - 1) * shift
    dy = (_rand(g, device) * 2 - 1) * shift
    flip = _rand(g, device) < 0.5
    tstd = float(getattr(cfg, "aug_contrast_min", 0.15)) + _rand(g, device) * (
        float(getattr(cfg, "aug_contrast_max", 0.45))
        - float(getattr(cfg, "aug_contrast_min", 0.15)))
    tchr = float(getattr(cfg, "aug_saturation_min", 0.10)) + _rand(g, device) * (
        float(getattr(cfg, "aug_saturation_max", 0.60))
        - float(getattr(cfg, "aug_saturation_min", 0.10)))
    return angle, scale, dx, dy, flip, tstd, tchr


def positive(cfg, truth, counter, device, stream="pos"):
    angle, scale, dx, dy, flip, tstd, tchr = _pick(cfg, counter, stream, device)
    patch, alpha = affine_expand(truth, angle, scale, dx, dy, flip, device)
    patch = _to_targets(patch, alpha, tstd, tchr)
    return _embed(cfg, patch, alpha, counter, stream, device, source=truth)


def negative(cfg, counter, device, pool=None, stream="neg"):
    """Mixed void, plain white noise, or a real photograph that is not the
    truth — the last one is what stops 'contains natural image content' from
    answering the objective outright."""
    c = cfg.channels
    H = W = cfg.image_size * max(1, int(cfg.aug_context_canvas_multiplier))
    frac = float(getattr(cfg, "neg_image_fraction", 0.0))
    if pool is not None and len(pool) and frac > 0.0:
        gk = host_gen(cfg, counter, stream + "-kind")
        if _rand(gk, device) < frac:
            gw = host_gen(cfg, counter, stream + "-which")
            base = pool[int(gw.integers(0, len(pool)))]
            angle, scale, dx, dy, flip, tstd, tchr = _pick(
                cfg, counter, stream + "-img", device)
            patch, alpha = affine_expand(base, angle, scale, dx, dy, flip, device)
            patch = _to_targets(patch, alpha, tstd, tchr)
            canvas, _m = _embed(cfg, patch, alpha, counter, stream + "-img",
                                device, source=base)
            # -1 EVERYWHERE, its own pixels included: it is not the truth
            return canvas, torch.zeros((H, W), device=device)
    canvas, _f = void(cfg, counter, stream, (c, H, W), device)
    return canvas, torch.zeros((H, W), device=device)


def negative_kind(cfg, counter, device, pool=None, stream="neg") -> str:
    """Which kind this counter produces, without building the canvas."""
    frac = float(getattr(cfg, "neg_image_fraction", 0.0))
    if pool is not None and len(pool) and frac > 0.0:
        if _rand(host_gen(cfg, counter, stream + "-kind")) < frac:
            return "image"
    g = host_gen(cfg, counter, stream + "-void")
    return ("white_plain"
            if _rand(g, device) < float(getattr(cfg, "void_white_fraction", 0.12))
            else "mixed_void")


def batch(cfg, truth, counter_base, batch_size, device, pool=None, stride=100003):
    """One training batch, entirely on `device`: [2B,C,H,W] and [2B,H,W].

    Same counter arithmetic as the numpy feeder (step * 100003 + j) so the two
    paths walk the same sample indices even though they draw different pixels.
    """
    pos = [positive(cfg, truth, counter_base + j, device) for j in range(batch_size)]
    neg = [negative(cfg, counter_base + j, device, pool=pool) for j in range(batch_size)]
    x = torch.stack([c for c, _ in pos] + [c for c, _ in neg])
    m = torch.stack([m for _, m in pos] + [m for _, m in neg])
    return x, m * 2.0 - 1.0                       # per-pixel target, +1 / -1


# ---------------------------------------------------------------------------
# WHICH PATH TO USE — decided by measurement, once per process.
# ---------------------------------------------------------------------------
_CHOICE = {}


def choose_source(cfg, truth_np, pool_np, device, batch_size, verbose=True):
    """Time the numpy feeder against the GPU builder and return the faster.

    NOT "use the GPU if CUDA exists". Three times in this project a change was
    made on reasoning that sounded right and cost a run: the batch-4 constant,
    the VRAM ceiling that implied one step per ninety seconds, and a probe that
    spent four minutes generating pixels that could not affect its answer. The
    GPU port is expected to win by a wide margin here, but expectation is what
    keeps being wrong, so the run measures both on the actual machine and takes
    whichever is faster. The numbers are printed, so the choice is auditable.

    Measured once per process and cached: the answer cannot change mid-run, and
    35 models x 20 rungs would otherwise pay for the comparison 700 times.
    """
    key = (str(device), int(batch_size), int(cfg.image_size),
           int(cfg.aug_context_canvas_multiplier))
    if key in _CHOICE:
        return _CHOICE[key]
    import time
    from spot.prefetch import BatchFeeder

    truth_t = torch.as_tensor(truth_np, device=device)
    pool_t = [torch.as_tensor(a, device=device) for a in (pool_np or [])]

    def _time_gpu():
        batch(cfg, truth_t, 0, batch_size, device, pool=pool_t)   # warm
        if str(device).startswith("cuda"):
            torch.cuda.synchronize()
        t = time.perf_counter(); n = 0
        while time.perf_counter() - t < 1.5:
            batch(cfg, truth_t, (n + 1) * 100003, batch_size, device, pool=pool_t)
            n += 1
        if str(device).startswith("cuda"):
            torch.cuda.synchronize()
        return n / (time.perf_counter() - t)

    def _time_cpu():
        f = BatchFeeder(truth_np, cfg, batch_size, 0)
        f.next_batch()
        t = time.perf_counter(); n = 0
        while time.perf_counter() - t < 1.5:
            f.next_batch(); n += 1
        r = n / (time.perf_counter() - t)
        f.close()
        return r

    try:
        gpu_rate = _time_gpu()
    except Exception as exc:              # a broken GPU path must not stop the run
        if verbose:
            print(f"  [canvas] GPU path unavailable ({exc!r}) — using numpy")
        _CHOICE[key] = ("cpu", 0.0, 0.0)
        return _CHOICE[key]
    cpu_rate = _time_cpu()
    which = "gpu" if gpu_rate > cpu_rate else "cpu"
    if verbose:
        print(f"  [canvas] batch {batch_size}: numpy {cpu_rate:6.2f}/s   "
              f"gpu {gpu_rate:6.2f}/s   -> {which.upper()} "
              f"({max(gpu_rate, cpu_rate) / max(min(gpu_rate, cpu_rate), 1e-9):.1f}x)")
    _CHOICE[key] = (which, cpu_rate, gpu_rate)
    return _CHOICE[key]


class BatchSource:
    """One interface over both paths, so train.py has a single call site.

    Whichever path wins the measurement, the loop asks for the next batch and
    receives tensors already on `device`. Keeping the choice behind one object
    is what stops the two paths from drifting: there is no second copy of the
    counter arithmetic and no second place to forget a `.to(device)`.
    """

    def __init__(self, cfg, truth_np, pool_np, device, batch_size, start_step,
                 stride=100003, verbose=True):
        self.cfg, self.device, self.B = cfg, device, int(batch_size)
        self.step = int(start_step)
        self.stride = int(stride)
        self.which, self.cpu_rate, self.gpu_rate = choose_source(
            cfg, truth_np, pool_np, device, batch_size, verbose=verbose)
        self._feeder = None
        if self.which == "gpu":
            self.truth = torch.as_tensor(truth_np, device=device)
            self.pool = [torch.as_tensor(a, device=device) for a in (pool_np or [])]
        else:
            from spot.prefetch import BatchFeeder
            self._feeder = BatchFeeder(truth_np, cfg, batch_size, start_step)

    def next_batch(self):
        if self.which == "gpu":
            x, tm = batch(self.cfg, self.truth, self.step * self.stride, self.B,
                          self.device, pool=self.pool)
            self.step += 1
            return x, tm
        canv, tmaps = self._feeder.next_batch()
        self.step += 1
        return (torch.from_numpy(canv).to(self.device),
                torch.from_numpy(tmaps).to(self.device))

    def close(self):
        if self._feeder is not None:
            self._feeder.close()
            self._feeder = None
