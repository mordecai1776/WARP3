# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/gpu_noise.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/gpu_noise.py
#  Used by   : gpu_compose.py; tests.
#  Uses      : torch; spot/noise.py (FAMILIES, ROUGH_FAMILIES — one registry).
#  Description:
#    THE VOID, ON THE DEVICE. A torch port of spot/noise.py.
#
#    WHY. Measured on Andrew's RTX 5060, canvas generation costs ~11 ms EACH
#    and does not fall as batch grows — 245 s to advance one 64-batch model by
#    178 steps, with the GPU idle the whole time. Threads do not overlap on
#    that box, and processes are the wrong answer on Windows: PyTorch uses
#    `spawn` there, and worker startup under spawn is a long-standing
#    performance problem (pytorch#12831, pytorch#153594) that our 735
#    feeder rebuilds across the ladder would pay over and over.
#
#    So the work moves to the device that is already sitting idle. Every family
#    is a tensor operation — FFT spectra, interpolated lattices, site distances,
#    sines — and none of it needed to be on the CPU in the first place.
#
#    DETERMINISM, AND HOW IT CHANGES. Draws come from a torch.Generator seeded
#    by the same blake2b(seed, counter, stream) digest the numpy path uses, so
#    replay is still exact FOR A GIVEN DEVICE. It is no longer portable across
#    machines: CUDA's RNG and reduction order are not promised to match another
#    GPU or driver. That is a real weakening of the determinism law and it is
#    stated here rather than discovered later. On CPU this path is bit-exact
#    across machines, so tests pin behaviour there.
#
#    THE OUTPUT IS NOT BYTE-IDENTICAL TO THE NUMPY VOID and was never going to
#    be — different interpolation, different FFT, different RNG. What must
#    survive is the DISTRIBUTION, because every shortcut guard is a statement
#    about the distribution: smoothness must not find the picture, no
#    photometric statistic may identify the truth, every family stays
#    reachable. Those are re-measured against this path in
#    tests/test_gpu_shortcut_parity.py rather than assumed.
#  User intention (Andrew 2026-07-25):
#    "look online for similar problems and look for a better fix" -> chose the
#    GPU port over processes (bad on Windows) and over a cheaper CPU void.
# ============================================================================
from __future__ import annotations

import hashlib

import torch

from spot.noise import FAMILIES, ROUGH_FAMILIES     # ONE registry, not a copy


def counter_seed(seed: int, counter: int, stream: str) -> int:
    """The numpy path's counter -> the 63-bit seed a torch Generator wants.

    Same blake2b digest of the stream name that spot/determinism.py uses, for
    the same reason: `hash()` is salted per process, so a run could not replay
    across a restart. Truncated to 63 bits because manual_seed wants a value
    that fits a signed 64-bit integer.
    """
    h = hashlib.blake2b(stream.encode("utf-8"), digest_size=8).digest()
    mixed = (int(seed) * 0x9E3779B97F4A7C15
             + int(counter) * 0xBF58476D1CE4E5B9
             + int.from_bytes(h, "little"))
    return mixed % (2 ** 63 - 1)


def make_gen(cfg, counter: int, stream: str, device) -> torch.Generator:
    """The DEVICE generator — for large arrays only. See host_gen."""
    g = torch.Generator(device=device)
    g.manual_seed(counter_seed(getattr(cfg, "seed", 0), counter, stream))
    return g


def host_gen(cfg, counter: int, stream: str):
    """The HOST generator — every scalar and every tiny array comes from here.

    THE RULE THAT MAKES THIS PATH FAST: never read a value back off the device
    while building a canvas. `float(torch.rand(..., device='cuda'))` looks
    harmless and is a full synchronisation — it blocks until everything queued
    ahead of it has finished. The first version of this module did that for the
    angle, the scale, the shift, the flip, both photometric targets, the embed
    scale, every family's parameters and the colour cast: about seventeen
    per canvas, so roughly two thousand device-to-host round trips per batch at
    batch 64. Measured on Andrew's machine the "GPU" path came out SLOWER than
    numpy — b8 went 30.2s to 62.1s. On CPU those calls cost nothing, which is
    exactly why testing here did not show it.

    So the split is: decisions and small parameters on the host, where they are
    free; only the big arrays on the device, where the work actually is. A
    happy side effect is that every DECISION — which families, the mix, the
    colour cast — is drawn from numpy's portable generator again, so those are
    reproducible across machines even though the pixels are not.
    """
    from spot.determinism import counter_rng
    return counter_rng(getattr(cfg, "seed", 0), counter, stream)


def _norm(a: torch.Tensor) -> torch.Tensor:
    """Scale to [-1,1] by its own extent, so families are comparable.

    The degenerate case is handled with clamp_min ON THE DEVICE rather than
    `if float(hi - lo) < 1e-9`. That comparison reads a value back and stalls
    the queue — and _norm is called once per channel per spectral family, so it
    was one of the busiest stall sites in the whole builder."""
    lo, hi = a.amin(), a.amax()
    return 2.0 * (a - lo) / (hi - lo).clamp_min(1e-9) - 1.0


def _spectral(g, c, h, w, exponent, device):
    """1/f**exponent — pink at 1.0, brown at 2.0. Natural images sit near 1.0,
    which is why this is the antidote to a smoothness shortcut."""
    fy = torch.fft.fftfreq(h, device=device).unsqueeze(1)
    fx = torch.fft.fftfreq(w, device=device).unsqueeze(0)
    f = torch.sqrt(fy * fy + fx * fx)
    f[0, 0] = 1.0
    amp = f.pow(-exponent)
    amp[0, 0] = 0.0                                   # drop DC: no flat offset
    ph = torch.rand((c, h, w), generator=g, device=device) * (2 * torch.pi)
    spec = amp.unsqueeze(0) * torch.exp(1j * ph)
    out = torch.fft.ifft2(spec).real
    return torch.stack([_norm(out[i]) for i in range(c)])


def _value(g, c, h, w, cells, device):
    """Value noise: random lattice, bilinearly upsampled. Blobby, edge-rich."""
    lat = torch.rand((1, c, cells + 1, cells + 1), generator=g, device=device) * 2 - 1
    return torch.nn.functional.interpolate(
        lat, size=(h, w), mode="bilinear", align_corners=True)[0]


def _fractal(g, c, h, w, octaves, device):
    out = torch.zeros((c, h, w), device=device)
    amp, cells = 1.0, 2
    for _ in range(octaves):
        out = out + amp * _value(g, c, h, w, cells, device)
        amp *= 0.5
        cells *= 2
    return _norm(out)


def _impulse(g, c, h, w, density, device):
    base = torch.randn((c, h, w), generator=g, device=device) * 0.25
    hit = torch.rand((c, h, w), generator=g, device=device) < density
    signs = torch.where(
        torch.rand((c, h, w), generator=g, device=device) < 0.5, -1.0, 1.0)
    return torch.clamp(torch.where(hit, signs, base), -1.0, 1.0)


def _stripes(g, hg, c, h, w, device):
    """Oriented bands at a random angle/frequency/phase, so ORIENTATION alone
    cannot say 'this is not the void'. Angle and frequency come from the HOST
    generator — they are plain Python floats used as constants in the kernel,
    and reading them off the device would stall it."""
    import math as _m
    ang = float(hg.uniform(0.0, _m.pi))
    freq = float(hg.uniform(2.0, 24.0))
    ys, xs = torch.meshgrid(
        torch.arange(h, device=device, dtype=torch.float32),
        torch.arange(w, device=device, dtype=torch.float32), indexing="ij")
    proj = (xs * _m.cos(ang) + ys * _m.sin(ang)) / max(h, w)
    phases = torch.rand((c, 1, 1), generator=g, device=device) * (2 * torch.pi)
    return torch.sin(2 * torch.pi * freq * proj.unsqueeze(0) + phases)


def _cellular(g, hg, c, h, w, sites, device):
    """Piecewise-constant Voronoi regions: real edges, flat interiors.

    Site positions and values are TINY (a few dozen numbers) — drawn on the
    host and uploaded once, which costs one small transfer instead of holding
    the device's queue open."""
    import numpy as _np
    py = torch.as_tensor(hg.integers(0, h, size=sites), device=device)
    px = torch.as_tensor(hg.integers(0, w, size=sites), device=device)
    vals = torch.as_tensor(
        hg.uniform(-1.0, 1.0, size=(c, sites)).astype(_np.float32), device=device)
    ys, xs = torch.meshgrid(
        torch.arange(h, device=device, dtype=torch.float32),
        torch.arange(w, device=device, dtype=torch.float32), indexing="ij")
    d = ((ys.unsqueeze(0) - py.view(-1, 1, 1).float()) ** 2
         + (xs.unsqueeze(0) - px.view(-1, 1, 1).float()) ** 2)
    idx = d.argmin(dim=0)                              # [H,W] site per pixel
    return torch.stack([vals[i][idx] for i in range(c)])


def _phase_scramble(g, c, h, w, source, device):
    """A REAL image with randomised Fourier phase: the true natural amplitude
    spectrum, no object. The hardest negative that is still not an image."""
    if source is None:
        return _spectral(g, c, h, w, 1.0, device)
    src = source
    if src.shape[-2] != h or src.shape[-1] != w:
        src = torch.nn.functional.interpolate(
            src.unsqueeze(0), size=(h, w), mode="bilinear", align_corners=False)[0]
    out = torch.empty((c, h, w), device=device)
    for i in range(c):
        sp = torch.fft.fft2(src[i % src.shape[0]])
        ph = torch.rand((h, w), generator=g, device=device) * (2 * torch.pi)
        out[i] = _norm(torch.fft.ifft2(sp.abs() * torch.exp(1j * ph)).real)
    return out


def _one(g, hg, family, c, h, w, device, source=None):
    # every parameter below is a HOST draw: no read-back, no stall
    r = lambda: float(hg.random())
    ri = lambda lo, hi: int(hg.integers(lo, hi))
    if family == "white":
        return torch.rand((c, h, w), generator=g, device=device) * 2 - 1
    if family == "gaussian":
        return torch.clamp(
            torch.randn((c, h, w), generator=g, device=device) * 0.5, -1, 1)
    if family == "pink":
        return _spectral(g, c, h, w, 0.8 + r() * 0.6, device)
    if family == "brown":
        return _spectral(g, c, h, w, 1.6 + r() * 0.8, device)
    if family == "value":
        return _value(g, c, h, w, ri(2, 24), device)
    if family == "fractal":
        return _fractal(g, c, h, w, ri(3, 6), device)
    if family == "impulse":
        return _impulse(g, c, h, w, 0.01 + r() * 0.11, device)
    if family == "stripes":
        return _stripes(g, hg, c, h, w, device)
    if family == "cellular":
        return _cellular(g, hg, c, h, w, ri(8, 60), device)
    if family == "phase_scramble":
        return _phase_scramble(g, c, h, w, source, device)
    return torch.rand((c, h, w), generator=g, device=device) * 2 - 1


def void(cfg, counter, stream, shape, device, source=None):
    """One void canvas on `device`. Mirrors spot.noise.void's DISTRIBUTION.

    Returns (canvas, families). Every choice — plain-white or not, which
    families, their weights, the grey coupling, the colour cast — is drawn from
    one counter-seeded generator, so the canvas replays exactly on this device.
    """
    import numpy as _np
    c, h, w = shape
    g = make_gen(cfg, counter, stream + "-void", device)   # big arrays only
    hg = host_gen(cfg, counter, stream + "-void")          # every decision

    # PLAIN WHITE NOISE, SOMETIMES. Inside void() so it lands on a positive's
    # background at the same rate as on a negative — if plain white appeared
    # only under negatives it would be a perfect label.
    if hg.random() < float(getattr(cfg, "void_white_fraction", 0.12)):
        return (torch.rand((c, h, w), generator=g, device=device) * 2 - 1,
                ["white_plain"])

    lo = int(getattr(cfg, "void_mix_min", 2))
    hi = int(getattr(cfg, "void_mix_max", 4))
    k = int(hg.integers(min(lo, hi), max(lo, hi) + 1))

    # weighted draw WITHOUT replacement, flat-spectrum families rarer.
    # On the host: it is a choice among ten names, not array work.
    rw = float(getattr(cfg, "void_rough_weight", 0.30))
    p = _np.array([rw if f in ROUGH_FAMILIES else 1.0 for f in FAMILIES],
                  dtype=_np.float64)
    p /= p.sum()
    fams = [str(f) for f in hg.choice(_np.array(FAMILIES, dtype=object),
                                      size=k, replace=False, p=p)]

    mix = hg.uniform(0.3, 1.0, size=k)
    mix = mix / mix.sum()
    out = torch.zeros((c, h, w), device=device)
    for f, wt in zip(fams, mix):
        out = out + float(wt) * _one(g, hg, f, c, h, w, device, source)

    if hg.random() < float(getattr(cfg, "void_grey_fraction", 0.25)):
        out = out.mean(dim=0, keepdim=True).expand(c, h, w).clone()

    if c >= 3:                                    # random colour, per canvas
        gmin = float(getattr(cfg, "void_colour_gain_min", 0.55))
        tint = float(getattr(cfg, "void_colour_tint", 0.45))
        gain = torch.as_tensor(
            hg.uniform(gmin, 1.0, size=(c, 1, 1)).astype(_np.float32), device=device)
        off = torch.as_tensor(
            hg.uniform(-tint, tint, size=(c, 1, 1)).astype(_np.float32), device=device)
        out = out * gain + off
    return torch.clamp(out, -1.0, 1.0), fams
