# Path: APEX/UHE/src/uhe/data/modalities.py
#
# Used by: data/generators/base.py, data/generators/image.py,
#          data/dataset.py, loss.py, metrics.py, decoder/head.py
# Uses:    uhe/config.py
#
# Description:
#   Modality schemas and BinaryFrame format. Every input to the UHE is
#   serialised into a BinaryFrame — a flat binary tensor with a fixed-size
#   header (modality id + metadata) followed by the variable-size content.
#
#   Layout of raw_binary (all values normalised to [0, 1]):
#     [0 : NUM_MODALITIES]              → one-hot modality indicator
#     [NUM_MODALITIES : NUM_MODALITIES + MAX_METADATA] → padded metadata
#     [NUM_MODALITIES + MAX_METADATA :] → padded content (max_content_size)
#
# User intention:
#   CLEAN: the binary layout is deterministic and self-describing. The
#     modality indicator at the start of every frame tells the decoder what
#     it is looking at before it reads a single content byte.
#   ADAPTIVE: adding a new modality is a schema addition — one new entry in
#     MODALITY_SCHEMAS and a new generator. No existing code changes.
#   SMOOTH: all values in the binary frame are float32 in [0, 1]. There is
#     no integer embedding, no tokenisation, no discrete jump anywhere.

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import torch
from torch import Tensor

# ── Modality IDs ────────────────────────────────────────────────────────────
# Canonical index → name mapping. Order must not change after first training.
# Intention: the modality_id is the index the decoder classifies into.
MODALITY_NAMES: list[str] = ["image", "file"]  # extend as generators are added
MODALITY_ID: dict[str, int] = {name: i for i, name in enumerate(MODALITY_NAMES)}
NUM_MODALITIES: int = len(MODALITY_NAMES)


# ── Metadata field schemas ──────────────────────────────────────────────────
# Each schema describes how to normalise a modality's metadata fields into
# float32 values in [0, 1] and how to reconstruct them back.
# Each field: (field_name, min_value, max_value)
# Normalisation: (raw - min) / (max - min)

IMAGE_METADATA_SCHEMA: list[tuple[str, float, float]] = [
    ("width",    1.0,  8192.0),   # chunk/image width in pixels
    ("height",   1.0,  8192.0),   # chunk/image height in pixels
    ("channels", 1.0,     4.0),   # 1=greyscale, 3=RGB, 4=RGBA
    ("bit_depth", 8.0,   16.0),   # bits per channel (8 or 16)
    ("format_id", 0.0,    7.0),   # encoded format index (png=0, jpg=1, etc.)
    ("source_width",  1.0, 8192.0),  # native source width before chunking
    ("source_height", 1.0, 8192.0),  # native source height before chunking
    ("row_start",     0.0, 8191.0),  # first native row represented by content
    ("row_count",     1.0, 8192.0),  # number of native rows represented
    ("resolution_bucket", 0.0, 8.0), # coarse native-resolution bucket
    ("raw_file_size", 0.0, 104857600.0), # original image file bytes, up to 100MB
    ("pass_index", 0.0, 511.0), # reconstruction pass line index
    ("pass_count", 1.0, 512.0), # total pass lines needed for this binary
    ("pass_start", 0.0, 104857600.0), # byte/value offset for this pass
    ("pass_length", 1.0, 104857600.0), # byte/value count for this pass
    ("pass_stride", 1.0, 512.0), # smooth interleave stride between pass values
]
IMAGE_METADATA_FIELDS: list[str] = [f for f, _, _ in IMAGE_METADATA_SCHEMA]

FILE_METADATA_SCHEMA: list[tuple[str, float, float]] = [
    ("file_size", 1.0, 1024.0 * 1024.0),  # up to 1MB
    ("extension_hash", 0.0, 999.0),       # hash of extension to float
]
FILE_METADATA_FIELDS: list[str] = [f for f, _, _ in FILE_METADATA_SCHEMA]

MODALITY_METADATA_SCHEMAS: dict[str, list[tuple[str, float, float]]] = {
    "image": IMAGE_METADATA_SCHEMA,
    "file": FILE_METADATA_SCHEMA,
}


# ── BinaryFrame ─────────────────────────────────────────────────────────────

@dataclass
class BinaryFrame:
    """Serialised representation of one sample as a flat binary tensor.

    Attributes:
        modality_id:      Integer index into MODALITY_NAMES.
        modality_name:    String name of the modality.
        metadata_raw:     Dict of raw (un-normalised) metadata values.
        metadata_tensor:  Normalised metadata values in [0, 1], shape (MAX_METADATA,).
                          Padded with 0.5 to MAX_METADATA length.
        content_tensor:   Normalised content values in [0, 1], shape (content_len,).
                          Unpadded — length varies per sample.
        content_shape:    Original shape of the content before flattening.
        raw_binary:       Full binary frame tensor, shape (header_size + content_len,).
                          Layout: [modality_onehot | metadata | content].
                          This is the direct input to the encoder.
    """

    modality_id: int
    modality_name: str
    metadata_raw: dict[str, Any]
    metadata_tensor: Tensor        # (MAX_METADATA,) in [0, 1]
    content_tensor: Tensor         # (content_len,) in [0, 1]
    content_shape: tuple[int, ...]
    raw_binary: Tensor             # (header_size + content_len,)


# ── Constants ───────────────────────────────────────────────────────────────
MAX_METADATA: int = 32  # matches DecoderConfig.max_metadata_size default


def header_size() -> int:
    """Size of the fixed header in each BinaryFrame.raw_binary."""
    return NUM_MODALITIES + MAX_METADATA


# ── Serialisation helpers ───────────────────────────────────────────────────

def normalise_metadata(
    raw: dict[str, Any],
    schema: list[tuple[str, float, float]],
) -> Tensor:
    """Normalise raw metadata values to [0, 1] using the modality schema.

    Pads to MAX_METADATA length with 0.5 (the centre of the normalised range).
    Intention: 0.5 is a neutral/unknown value — it is the furthest from both
    extremes. The decoder should treat padded fields as 'no information'.
    """
    values: list[float] = []
    for field_name, lo, hi in schema:
        raw_val = float(raw.get(field_name, (lo + hi) / 2.0))
        normalised = (raw_val - lo) / max(hi - lo, 1e-8)
        values.append(float(torch.tensor(normalised).clamp(0.0, 1.0).item()))
    # Pad to MAX_METADATA with 0.5.
    while len(values) < MAX_METADATA:
        values.append(0.5)
    return torch.tensor(values[:MAX_METADATA], dtype=torch.float32)


def denormalise_metadata(
    tensor: Tensor,
    schema: list[tuple[str, float, float]],
) -> dict[str, float]:
    """Convert normalised metadata tensor back to raw values."""
    result = {}
    for i, (field_name, lo, hi) in enumerate(schema):
        if i >= len(tensor):
            break
        result[field_name] = float(tensor[i].clamp(0.0, 1.0).item()) * (hi - lo) + lo
    return result


def build_binary_frame(
    modality_name: str,
    metadata_raw: dict[str, Any],
    content: Tensor,
    content_shape: tuple[int, ...],
) -> BinaryFrame:
    """Assemble a BinaryFrame from raw components.

    Args:
        modality_name: One of MODALITY_NAMES.
        metadata_raw:  Dict of un-normalised metadata values.
        content:       Flat float32 content tensor in [0, 1], shape (N,).
        content_shape: Original shape before flattening (for reconstruction).

    Returns:
        A fully populated BinaryFrame with raw_binary ready for the encoder.
    """
    modality_id = MODALITY_ID[modality_name]
    schema = MODALITY_METADATA_SCHEMAS[modality_name]

    # One-hot modality indicator: (NUM_MODALITIES,) in [0, 1].
    modality_onehot = torch.zeros(NUM_MODALITIES, dtype=torch.float32)
    modality_onehot[modality_id] = 1.0

    # Normalised metadata: (MAX_METADATA,).
    metadata_tensor = normalise_metadata(metadata_raw, schema)

    # Content tensor: already normalised, shape (N,).
    content_tensor = content.float().clamp(0.0, 1.0)

    # Concatenate into the full binary frame.
    raw_binary = torch.cat([modality_onehot, metadata_tensor, content_tensor], dim=0)

    return BinaryFrame(
        modality_id=modality_id,
        modality_name=modality_name,
        metadata_raw=metadata_raw,
        metadata_tensor=metadata_tensor,
        content_tensor=content_tensor,
        content_shape=content_shape,
        raw_binary=raw_binary,
    )


def frame_to_target(
    frame: BinaryFrame,
    max_content_size: int,
) -> tuple[Tensor, Tensor, Tensor]:
    """Extract decoder training targets from a BinaryFrame.

    Returns:
        modality_target:  LongTensor scalar — the ground-truth modality class index.
        metadata_target:  FloatTensor (MAX_METADATA,) — normalised metadata values.
        content_target:   FloatTensor (max_content_size,) — normalised content values,
                          truncated or padded to max_content_size.

    Intention: the three targets map to the three decoder heads:
      - modality_target  → cross-entropy loss (pass/fail)
      - metadata_target  → BCE loss per field (pass/fail)
      - content_target   → MSE loss (% accuracy)
    Content is truncated to max_content_size. If the content is shorter,
    it is padded with 0.5 (neutral). The loss mask ignores padded positions.
    """
    modality_target = torch.tensor(frame.modality_id, dtype=torch.long)
    metadata_target = frame.metadata_tensor.clone()

    content = frame.content_tensor
    content_len = content.shape[0]
    if content_len > max_content_size:
        pass_count = max(1, int(frame.metadata_raw.get("pass_count", math.ceil(content_len / max_content_size))))
        pass_index = max(0, min(pass_count - 1, int(frame.metadata_raw.get("pass_index", 0))))
        segment = content[pass_index::pass_count]
        if segment.shape[0] > max_content_size:
            content_target = torch.nn.functional.interpolate(
                segment.view(1, 1, -1),
                size=max_content_size,
                mode="linear",
                align_corners=False,
            ).view(-1).clamp(0.0, 1.0)
        elif segment.shape[0] < max_content_size:
            padding = torch.full((max_content_size - segment.shape[0],), 0.5, dtype=torch.float32)
            content_target = torch.cat([segment, padding], dim=0)
        else:
            content_target = segment
    elif content_len == max_content_size:
        content_target = content
    else:
        padding = torch.full((max_content_size - content_len,), 0.5, dtype=torch.float32)
        content_target = torch.cat([content, padding], dim=0)

    # content_mask: 1.0 for real positions, 0.0 for padding.
    # Returned as part of content_target is not ideal — callers use the mask
    # to avoid penalising the decoder for padded positions.
    # We pack it as a second return value via a separate helper for clarity.
    return modality_target, metadata_target, content_target


def content_mask(content_len: int, max_content_size: int) -> Tensor:
    """Boolean mask: True for real content positions, False for padding."""
    mask = torch.zeros(max_content_size, dtype=torch.bool)
    mask[:max_content_size if content_len > max_content_size else content_len] = True
    return mask


# ── Pixel-target helpers (bytes-in → pixels-out) ────────────────────────────
# User intention (decision 2026-05-31): the decoder reconstructs the DECODED
# IMAGE the input bytes represent, not the compressed bytes themselves. The
# encoder INPUT stays binary-only (raw_binary is unchanged); only the content
# TARGET becomes pixels. Smooth/learnable objective; every reconstruction is a
# genuinely renderable image. frame_to_target above still owns modality+metadata
# extraction; for image frames the dataset overrides its content_target with the
# pixel target produced here.

def decode_image_pixels(file_bytes: Tensor) -> "Tensor | None":
    """Decode a normalised uint8/255 byte tensor as an image → (C, H, W) in [0, 1].

    Returns None if the bytes are not a decodable image (e.g. the rare non-image
    'file' modality, or a truncated stream), so the caller can fall back to an
    empty-content mask rather than fabricate a pixel target.
    Intention: CLEAN — one decode path shared by every generator, since all
    generators emit encoded image-file bytes as content. SMOOTH — continuous
    pixel values out, no quantisation imposed here.
    """
    import io
    try:
        from PIL import Image
        import numpy as np
    except Exception:
        return None
    try:
        data = (
            file_bytes.detach().cpu().clamp(0.0, 1.0)
            .mul(255.0).round().to(torch.uint8).numpy().tobytes()
        )
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            arr = np.asarray(im).astype("float32") / 255.0
    except Exception:
        return None
    t = torch.from_numpy(arr)
    if t.ndim == 2:
        t = t.unsqueeze(0)                    # (1, H, W) greyscale
    else:
        t = t.permute(2, 0, 1).contiguous()   # (H, W, C) → (C, H, W)
    return t.clamp(0.0, 1.0)


def fit_pixels_to_content(
    pixels: Tensor,
    max_content_size: int,
) -> "tuple[Tensor, Tensor, dict[str, int]]":
    """Aspect-preserving fit of (C, H, W) pixels into a max_content_size target.

    ADAPTIVE: the image is scaled by the single factor that makes C·H·W just fit
    the budget; it is never upscaled past native, so no detail is invented. The
    remaining positions are neutral 0.5 padding that the mask excludes. SMOOTH:
    bilinear resize, no hard cropping. Flattening is row-major over (C, H, W);
    viz must reshape with the same order and the returned target_c/h/w.

    Returns:
        content_target: (max_content_size,) in [0, 1], pixels then 0.5 padding.
        mask:           (max_content_size,) bool, True over the real C·H·W cells.
        shape:          {"target_c", "target_h", "target_w"} of the fitted image.
    """
    import torch.nn.functional as F

    c, h, w = int(pixels.shape[0]), int(pixels.shape[1]), int(pixels.shape[2])
    budget = max(1, int(max_content_size))
    total = c * h * w

    if total > budget:
        scale = (budget / total) ** 0.5
        new_h = max(1, int(h * scale))
        new_w = max(1, int(w * scale))
        # Rounding can overshoot the budget by a few cells — shrink the longer
        # side until it fits. Adaptive boundary, not a hard pre-set size.
        while c * new_h * new_w > budget and (new_h > 1 or new_w > 1):
            if new_h >= new_w and new_h > 1:
                new_h -= 1
            elif new_w > 1:
                new_w -= 1
            else:
                new_h = max(1, new_h - 1)
        resized = F.interpolate(
            pixels.unsqueeze(0), size=(new_h, new_w),
            mode="bilinear", align_corners=False,
        ).squeeze(0)
    else:
        new_h, new_w = h, w
        resized = pixels

    flat = resized.clamp(0.0, 1.0).reshape(-1)
    n = int(flat.shape[0])
    if n < budget:
        pad = torch.full((budget - n,), 0.5, dtype=torch.float32)
        content_target = torch.cat([flat, pad], dim=0)
    else:
        content_target = flat[:budget]
        n = budget
    mask = torch.zeros(budget, dtype=torch.bool)
    mask[:n] = True
    return content_target, mask, {"target_c": c, "target_h": new_h, "target_w": new_w}


def pixel_target_from_bytes(
    file_bytes: Tensor,
    max_content_size: int,
) -> "tuple[Tensor, Tensor, dict[str, int]] | None":
    """Convenience: decode image bytes then fit to the content budget.

    Returns None when the bytes are not a decodable image, so callers can mask
    content off for the rare non-image 'file' modality instead of inventing one.
    """
    pixels = decode_image_pixels(file_bytes)
    if pixels is None:
        return None
    return fit_pixels_to_content(pixels, max_content_size)
