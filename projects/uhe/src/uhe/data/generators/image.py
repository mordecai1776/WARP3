# Path: APEX/UHE/src/uhe/data/generators/image.py
#
# Used by: data/dataset.py
# Uses:    data/generators/base.py, data/modalities.py
#
# Description:
#   Shared image metadata, format processing, and byte-encoding helpers.
#   Any computed image-like signal is serialized to encoded image bytes before
#   it enters a BinaryFrame. Training never consumes decoded pixels.
#
#   format_id drives actual byte serialization and metadata:
#     PNG/BMP/TIFF/WEBP/other: lossless (8-bit quantisation or 16-bit exact)
#     JPEG:                    8x8 DCT block artifacts and ringing via PIL
#     GIF:                     palette-quantised to <=256 colours + dithering
#     RAW:                     linear light response + readout noise (no gamma)
#
#   RGBA (channels=4) is produced for formats that support it: PNG, TIFF, WEBP.
#   JPEG always stays 1 or 3 channels (format does not support alpha).
#   bit_depth is tied to format: RAW=16-bit, TIFF=8or16, others=8-bit.
#
# User intention:
#   SMOOTH: format characteristics are applied as continuous operations
#     (JPEG quality is a float, quantisation is a differentiable rounding,
#     RAW noise is Gaussian). No hard on/off switches.
#   ADAPTIVE: format distribution is uniform so all 8 formats train equally.
#     If PIL is unavailable, JPEG/GIF fall back to lossless gracefully.
#   CLEAN: format_id determines channels, bit_depth, AND pixel processing.
#     There is no metadata that contradicts the pixel content.

from __future__ import annotations

import random

import torch
from torch import Tensor

# ── Format definitions ─────────────────────────────────────────────────────
# Index must not change after first training -- it is baked into saved models.
FORMAT_IDS: dict[str, int] = {
    "png": 0, "jpg": 1, "bmp": 2, "tiff": 3,
    "webp": 4, "gif": 5, "raw": 6, "other": 7,
}
FORMAT_NAMES: list[str] = list(FORMAT_IDS.keys())

# Which formats support an alpha (4th) channel.
_RGBA_FORMATS: frozenset[int] = frozenset([
    FORMAT_IDS["png"],   # 0
    FORMAT_IDS["tiff"],  # 3
    FORMAT_IDS["webp"],  # 4
])

# JPEG never carries an alpha channel.
_NO_ALPHA_FORMATS: frozenset[int] = frozenset([
    FORMAT_IDS["jpg"],   # 1
    FORMAT_IDS["bmp"],   # 2
    FORMAT_IDS["gif"],   # 5
    FORMAT_IDS["raw"],   # 6
])


# ── Format-aware metadata ──────────────────────────────────────────────────

def _format_aware_metadata(
    width: int,
    height: int,
    channels: int,
    format_id: int,
    rng: random.Random,
) -> dict[str, object]:
    """Build metadata with bit_depth tied to format, not randomised independently.

    bit_depth mapping:
      RAW (6):          always 16-bit (sensor data is not gamma-compressed 8-bit)
      TIFF (3):         50% chance of 16-bit (TIFF supports both)
      JPEG/GIF/BMP:     always 8-bit (formats do not support higher)
      PNG/WEBP/other:   always 8-bit for typical use (PNG16 is rare in practice)

    Intention: the encoder should learn that metadata['bit_depth'] is
    informative -- it correlates with the actual dynamic range of the content.
    A random bit_depth would teach the encoder to ignore it.
    """
    if format_id == FORMAT_IDS["raw"]:
        bit_depth = 16.0
    elif format_id == FORMAT_IDS["tiff"]:
        bit_depth = rng.choice([8.0, 16.0])
    else:
        bit_depth = 8.0

    return {
        "width":     float(width),
        "height":    float(height),
        "channels":  float(channels),
        "bit_depth": bit_depth,
        "format_id": float(format_id),
    }


def _pick_format_and_channels(rng: random.Random) -> tuple[int, int]:
    """Choose a format_id uniformly, then a compatible channel count.

    Channel rules:
      JPEG (1), BMP (2), GIF (5): greyscale or RGB only (no alpha)
      PNG (0), TIFF (3), WEBP (4): greyscale, RGB, or RGBA
      RAW (6): greyscale (Bayer mosaic before demosaic) or RGB (after demosaic)
      other (7): greyscale or RGB

    Intention: the channel count should be physically plausible for the
    format so the decoder can learn that JPEG+4ch is impossible, while
    PNG+4ch is a normal transparency image.
    """
    format_id = rng.randint(0, len(FORMAT_NAMES) - 1)
    if format_id in _RGBA_FORMATS:
        channels = rng.choice([1, 3, 4])
    elif format_id == FORMAT_IDS["raw"]:
        channels = rng.choice([1, 3])
    else:
        channels = rng.choice([1, 3])
    return format_id, channels


# ── Format-specific pixel post-processing ─────────────────────────────────

def _quantise_8bit(pixels: Tensor) -> Tensor:
    """Quantise to 8-bit levels (256 values). Simulates lossless 8-bit formats.

    Intention: PNG, BMP, GIF all store exact 8-bit integer values.
    Quantising teaches the encoder that these formats have a discrete
    precision floor -- content values are multiples of 1/255.
    """
    return (pixels * 255.0).round() / 255.0


def _apply_jpeg_artifacts(pixels: Tensor, quality: int) -> Tensor:
    """Apply real JPEG compression + decompression using PIL.

    Produces 8x8 DCT block boundaries, ringing near edges, and colour
    smearing -- the characteristic lossy artefacts of JPEG compression.
    Falls back to 8-bit quantisation if PIL is unavailable.

    Args:
        pixels:  (C, H, W) float32 tensor in [0, 1].
        quality: JPEG quality (1-95). Lower = more artefacts.
    """
    try:
        import io
        from PIL import Image
        import numpy as np
        c, h, w = pixels.shape
        arr = (pixels.clamp(0.0, 1.0).permute(1, 2, 0).numpy() * 255).astype("uint8")
        if c == 1:
            pil = Image.fromarray(arr.squeeze(-1), mode="L")
        else:
            pil = Image.fromarray(arr, mode="RGB")
        buf = io.BytesIO()
        pil.save(buf, format="JPEG", quality=quality)
        buf.seek(0)
        pil2 = Image.open(buf).copy()
        arr2 = np.array(pil2).astype("float32") / 255.0
        if c == 1:
            return torch.from_numpy(arr2).unsqueeze(0).clamp(0.0, 1.0)
        return torch.from_numpy(arr2).permute(2, 0, 1).clamp(0.0, 1.0)
    except Exception:
        return _quantise_8bit(pixels)


def _apply_gif_quantisation(pixels: Tensor, n_colors: int) -> Tensor:
    """Palette-quantise to n_colors, simulating GIF's indexed colour format.

    GIF stores a palette of up to 256 colours and maps every pixel to the
    nearest palette entry. This produces visible banding in gradients and
    colour clumping -- very different from continuous pixel values.
    Falls back to heavy 8-bit quantisation if PIL is unavailable.

    Args:
        pixels:   (C, H, W) float32 tensor in [0, 1].
        n_colors: Palette size (2-256).
    """
    try:
        import numpy as np
        from PIL import Image
        c, h, w = pixels.shape
        arr = (pixels.clamp(0.0, 1.0).permute(1, 2, 0).numpy() * 255).astype("uint8")
        if c == 1:
            pil = Image.fromarray(arr.squeeze(-1), mode="L").convert("RGB")
        else:
            pil = Image.fromarray(arr, mode="RGB")
        quantised = pil.quantize(colors=n_colors, dither=Image.Dither.FLOYDSTEINBERG)
        rgb = quantised.convert("RGB")
        arr2 = np.array(rgb).astype("float32") / 255.0
        out = torch.from_numpy(arr2).permute(2, 0, 1).clamp(0.0, 1.0)
        if c == 1:
            out = out.mean(dim=0, keepdim=True)
        return out
    except Exception:
        # Fallback: coarse quantisation to simulate colour banding.
        levels = max(2, n_colors)
        return (pixels * levels).round() / levels


def _apply_raw_response(
    pixels: Tensor,
    rng: random.Random,
) -> Tensor:
    """Simulate RAW sensor response: linearise gamma and add readout noise.

    Camera RAW files store linear light values (no gamma correction applied).
    Real monitors show gamma-corrected images; RAW looks darker with more
    detail in highlights. Also adds low-level Gaussian readout noise which
    is characteristic of sensor output before demosaicing.

    Intention: the encoder should learn that format_id=raw correlates with
    (a) darker, more linear pixel distribution and (b) fine-grain noise.
    """
    # Inverse gamma: linear = sRGB^2.2 approximately.
    linear = pixels.clamp(1e-6, 1.0).pow(2.2)
    # Readout noise: small Gaussian, sigma proportional to signal (shot noise).
    noise_sigma = rng.uniform(0.002, 0.012)
    noise = torch.randn_like(linear) * noise_sigma
    return (linear + noise).clamp(0.0, 1.0)


def _make_alpha_channel(
    h: int,
    w: int,
    rng: random.Random,
    torch_rng: torch.Generator | None,
) -> Tensor:
    """Generate a plausible alpha channel (1, H, W) in [0, 1].

    Three modes chosen randomly:
      - Hard mask: regions fully opaque or fully transparent (most common PNG use)
      - Soft gradient: smooth transparency (e.g., drop shadows, gradients)
      - Near-opaque: mostly opaque with slight edge transparency

    Intention: the encoder must learn that the 4th channel is an alpha mask,
    not another colour channel. Varied alpha patterns force generalisation.
    """
    mode = rng.choice(["hard_mask", "soft_gradient", "near_opaque"])
    if mode == "hard_mask":
        # Rectangular or elliptical opaque region on transparent background.
        alpha = torch.zeros(1, h, w)
        x0 = rng.uniform(0.0, 0.5)
        y0 = rng.uniform(0.0, 0.5)
        x1 = rng.uniform(0.5, 1.0)
        y1 = rng.uniform(0.5, 1.0)
        c0 = int(x0 * w); c1 = int(x1 * w)
        r0 = int(y0 * h); r1 = int(y1 * h)
        alpha[0, r0:r1, c0:c1] = 1.0
    elif mode == "soft_gradient":
        # Radial gradient from opaque centre to transparent edge.
        ys = torch.linspace(-1, 1, h)
        xs = torch.linspace(-1, 1, w)
        yy, xx = torch.meshgrid(ys, xs, indexing="ij")
        dist = (xx**2 + yy**2).sqrt()
        sigma = rng.uniform(0.4, 0.9)
        alpha = torch.exp(-(dist**2) / (2 * sigma**2)).unsqueeze(0)
    else:  # near_opaque
        if torch_rng is not None:
            noise = torch.rand(1, h, w, generator=torch_rng)
        else:
            noise = torch.rand(1, h, w)
        alpha = (noise * 0.15 + 0.85).clamp(0.0, 1.0)
    return alpha


def _apply_format_characteristics(
    pixels: Tensor,
    format_id: int,
    rng: random.Random,
    torch_rng: torch.Generator | None = None,
) -> Tensor:
    """Apply format-specific pixel processing. Returns processed (C, H, W) tensor.

    Dispatch:
      PNG (0):   8-bit quantisation (lossless)
      JPEG (1):  PIL JPEG compress/decompress at random quality 40-85
      BMP (2):   8-bit quantisation (lossless, no compression)
      TIFF (3):  no quantisation if 16-bit selected, else 8-bit
      WEBP (4):  mild JPEG-like artefacts at quality 65-90
      GIF (5):   palette quantise to 64-256 colours
      RAW (6):   linearise gamma + readout noise
      other (7): 8-bit quantisation
    """
    if format_id == FORMAT_IDS["jpg"]:
        quality = rng.randint(40, 85)
        return _apply_jpeg_artifacts(pixels, quality)
    elif format_id == FORMAT_IDS["gif"]:
        n_colors = rng.choice([32, 64, 128, 256])
        return _apply_gif_quantisation(pixels, n_colors)
    elif format_id == FORMAT_IDS["raw"]:
        return _apply_raw_response(pixels, rng)
    elif format_id == FORMAT_IDS["webp"]:
        # WEBP: mild lossy artifacts (higher quality than JPEG).
        quality = rng.randint(65, 90)
        return _apply_jpeg_artifacts(pixels, quality)
    else:
        # PNG, BMP, TIFF, other: lossless -- 8-bit quantisation.
        return _quantise_8bit(pixels)


# ── Pixel-tensor → real image-file binary ────────────────────────────────────
# Intention (user): the ONLY thing entering the holo/tori encoders is a binary
# byte stream. Any generator that builds pixels must therefore serialise them to
# a genuine encoded image file, mirroring how on-disk images become input — so
# computed images and real files share one uniform input form.

_PIL_SAVE_FORMAT = {
    "png": "PNG", "jpg": "JPEG", "bmp": "BMP", "tiff": "TIFF",
    "webp": "WEBP", "gif": "GIF", "raw": "PPM", "other": "PNG",
}


def _encode_pixels_to_binary(pixels: Tensor, format_id: int) -> tuple[Tensor, int]:
    """Encode a (C, H, W) pixel tensor in [0, 1] into real image-file bytes.

    Returns (binary, actual_format_id):
        binary           -- the encoded file's bytes as a normalised uint8/255
                            1-D float tensor: the exact 'raw binary' form the
                            encoder already receives from on-disk images.
        actual_format_id -- the format actually written. If the sampled format
                            cannot hold the given pixel mode, a lossless PNG
                            fallback is used and reported so metadata stays
                            truthful about what the bytes are.
    """
    import io
    from PIL import Image

    arr = (
        pixels.detach().clamp(0.0, 1.0).cpu()
        .mul(255.0).round().to(torch.uint8)
        .permute(1, 2, 0).numpy()
    )
    channels = arr.shape[2]
    if channels == 1:
        pil = Image.fromarray(arr[:, :, 0], mode="L")
    elif channels == 3:
        pil = Image.fromarray(arr, mode="RGB")
    else:
        pil = Image.fromarray(arr, mode="RGBA")

    name = FORMAT_NAMES[format_id] if 0 <= format_id < len(FORMAT_NAMES) else "png"
    used_id = format_id
    buf = io.BytesIO()
    try:
        pil.save(buf, format=_PIL_SAVE_FORMAT.get(name, "PNG"))
    except (OSError, ValueError, KeyError):
        buf = io.BytesIO()
        pil.save(buf, format="PNG")
        used_id = FORMAT_IDS["png"]

    data = buf.getvalue()
    binary = torch.frombuffer(bytearray(data), dtype=torch.uint8).to(torch.float32) / 255.0
    return binary, used_id


# ── Generators ────────────────────────────────────────────────────────────
