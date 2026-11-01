# Path: APEX/UHE/src/uhe/viz.py
#
# Used by: trainer.py
# Uses:    data/generators/real_image.py, data/generators/image.py,
#          data/modalities.py, model.py
#
# Description:
#   Saves input vs reconstruction image pairs after each training epoch.
#   The trainer calls save_reconstruction_samples() which:
#     1. Grabs a fixed set of visualization frames (same frames every epoch).
#        Real images from the training dataset are used when available.
#        Falls back to synthetic generators if no real dataset is present.
#     2. Runs them through the model in eval mode (encode -> decode).
#     3. Reshapes input content and predicted content back to image arrays.
#     4. Saves individual side-by-side PNGs: epoch_XXXX_sample_NN.png
#     5. Saves a composite overview grid:    epoch_XXXX_overview.png
#     6. Saves a per-epoch JSON metrics record.
#
#   All samples are saved under run_dir/samples/ so the GUI can watch the
#   folder and display new images as they arrive.
#
# User intention:
#   CLEAN: each epoch produces exactly N_VIZ individual files + 1 overview.
#     Old epochs are never overwritten so the full history is preserved.
#   SMOOTH: the same fixed frames are used every epoch so the user can track
#     a specific image across all epochs and see the model gradually improve.
#   ADAPTIVE: real images are preferred when available; synthetic fallback
#     when not. N_VIZ is large enough to show a meaningful cross-section.

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import TYPE_CHECKING

import torch
import torch.nn.functional as F
from torch import Tensor

if TYPE_CHECKING:
    from uhe.model import UHEModel

# Number of sample pairs saved per epoch.
# Intention: 16 gives a 4x4 grid in the overview — enough variety to see
# which kinds of content the decoder handles well vs. poorly.
N_VIZ = 16
# Scale factor for individual side-by-side PNGs (makes small images readable).
_PAIR_SCALE = 3
# Overview grid columns.
_OVERVIEW_COLS = 4


def _make_viz_frames(
    n: int,
    seed: int = 999,
    data_root: str | None = None,
    custom_image_dirs: list[str] | None = None,
    max_content_size: int = 36864,
) -> list[tuple]:
    """Generate N fixed visualization frames (same every epoch).

    Mixes custom folder images/files and standard dataset real/synthetic samples.
    """
    import random as _rnd
    _r = _rnd.Random(seed)

    custom_items = []
    if custom_image_dirs:
        try:
            from uhe.data.generators.real_image import get_custom_image_cache
            for folder in custom_image_dirs:
                if folder.strip():
                    custom_items.extend(get_custom_image_cache(folder, max_content_size=max_content_size))
        except Exception:
            pass

    n_custom = min(n // 2, len(custom_items)) if custom_items else 0
    n_standard = n - n_custom
    frames_out = []

    # 1. Pick custom items (images and files)
    if n_custom > 0:
        selected_custom = _r.sample(custom_items, n_custom)
        from uhe.data.modalities import build_binary_frame
        for item in selected_custom:
            if item["type"] == "image":
                # Custom image items carry the file PATH, not decoded content
                # (mirrors CustomFolderGenerator.generate): load the raw file
                # bytes on demand so viz frames match the training pipeline.
                from uhe.data.generators.real_image import _raw_file_binary
                content = _raw_file_binary(item["path"])
                w = int(item.get("width", 1))
                h = int(item.get("height", 1))
                suffix = Path(item.get("path", "")).suffix.lower().lstrip(".")
                format_id = {"png": 0, "jpg": 1, "jpeg": 1, "bmp": 2, "tiff": 3, "webp": 4, "gif": 5}.get(suffix, 7)
                meta = {
                    "width": float(w), "height": float(h),
                    "channels": 3.0, "bit_depth": 8.0, "format_id": float(format_id),
                    "source_width": float(w), "source_height": float(h),
                    "row_start": 0.0, "row_count": float(h),
                    "resolution_bucket": 0.0,
                    "raw_file_size": float(item.get("file_size", content.numel())),
                }
                frame = build_binary_frame("image", meta, content, (content.numel(),))
                frames_out.append((frame, frame.content_shape))
            else:
                continue

    if n_standard > 0:
        standard_frames = []
        try:
            from uhe.data.generators.real_image import RealFeatureMapGenerator, RealImageGenerator
            rng = torch.Generator()
            rng.manual_seed(seed)
            image_gen = RealImageGenerator(data_root=data_root or "../data", seed=seed)
            feature_gen = RealFeatureMapGenerator(data_root=data_root or "../data", seed=seed + 1)
            for _ in range(n_standard):
                gen = feature_gen if len(standard_frames) % 2 else image_gen
                frame = gen.generate(rng)
                if len(frame.content_tensor) <= max_content_size:
                    standard_frames.append((frame, frame.content_shape))
        except Exception:
            pass
        frames_out.extend(standard_frames)
        n_standard = 0

    # 2. Standard frames from FileSamplerGenerator (same source as training).
    # Intention: CLEAN — viz never triggers a network download. FileSamplerGenerator
    # indexes whatever files exist locally (the UHE source tree at minimum) and
    # falls back to StructuredBytesGenerator automatically if nothing is found.
    # This mirrors the training data pipeline exactly and requires no data_root.
    if n_standard > 0:
        standard_frames = []
        try:
            from uhe.data.generators.binary import FileSamplerGenerator
            # Collect scan directories: custom dirs + data_root if it exists.
            scan_dirs = []
            if custom_image_dirs:
                scan_dirs.extend(
                    d for d in custom_image_dirs
                    if d.strip() and Path(d).exists()
                )
            if data_root and Path(data_root).exists():
                scan_dirs.append(data_root)
            # Always include the UHE package tree as a guaranteed local source.
            _pkg_root = Path(__file__).parent.parent.parent
            scan_dirs.append(str(_pkg_root))

            sampler = FileSamplerGenerator(
                scan_dirs=scan_dirs,
                max_content_size=max_content_size,
                seed=seed,
            )
            rng = torch.Generator()
            rng.manual_seed(seed)
            for _ in range(n_standard):
                frame = sampler.generate()
                standard_frames.append((frame, frame.content_shape))
        except Exception:
            pass

        # Synthetic fallback if FileSamplerGenerator raised unexpectedly.
        if len(standard_frames) < n_standard:
            from uhe.data.generators.binary import StructuredBytesGenerator
            struct_gen = StructuredBytesGenerator(
                max_content_size=max_content_size, seed=seed
            )
            rng = torch.Generator()
            rng.manual_seed(seed)
            for _ in range(n_standard - len(standard_frames)):
                frame = struct_gen.generate()
                standard_frames.append((frame, frame.content_shape))

        frames_out.extend(standard_frames)

    return frames_out


_VIZ_FRAMES: list | None = None
_VIZ_DATA_ROOT: str | None = None
_VIZ_CUSTOM_DIRS: list | None = None


def _get_viz_frames(
    data_root: str | None = None,
    custom_image_dirs: list[str] | None = None,
    max_content_size: int = 36864,
) -> list:
    """Return cached viz frames, rebuilding if config paths changed."""
    global _VIZ_FRAMES, _VIZ_DATA_ROOT, _VIZ_CUSTOM_DIRS
    if _VIZ_FRAMES is None or (
        data_root is not None and _VIZ_DATA_ROOT != data_root
    ) or (
        custom_image_dirs is not None and _VIZ_CUSTOM_DIRS != custom_image_dirs
    ):
        _VIZ_FRAMES = _make_viz_frames(
            N_VIZ,
            data_root=data_root,
            custom_image_dirs=custom_image_dirs,
            max_content_size=max_content_size,
        )
        _VIZ_DATA_ROOT = data_root
        _VIZ_CUSTOM_DIRS = custom_image_dirs
    return _VIZ_FRAMES


def _to_pil(t: Tensor):
    """Convert a (C, H, W) float tensor in [0, 1] to a PIL RGB Image.

    Handles 1-channel (greyscale), 3-channel (RGB), and 4-channel (RGBA).
    RGBA is composited over a white background so the alpha is visible in the
    side-by-side PNG without requiring RGBA-aware viewers.
    Intention: RGBA was added to the generators but this function only
    handled 1 and 3 channels -- adding compositing here keeps all channel
    counts renderable without changing the display format.
    """
    from PIL import Image
    t = t.clamp(0.0, 1.0)
    c = t.shape[0]
    if c == 1:
        arr = (t.squeeze(0).numpy() * 255).astype("uint8")
        return Image.fromarray(arr, mode="L").convert("RGB")
    if c == 4:
        # Composite RGBA over white background: out = rgb * alpha + 1 * (1 - alpha)
        rgb   = t[:3]
        alpha = t[3:4]
        t = (rgb * alpha + (1.0 - alpha)).clamp(0.0, 1.0)
    arr = (t.permute(1, 2, 0).numpy() * 255).astype("uint8")
    return Image.fromarray(arr, mode="RGB")


def _tensor_bytes(values: Tensor) -> bytes:
    """Convert normalised byte values back to a byte string."""
    return bytes(values.detach().clamp(0.0, 1.0).mul(255.0).round().to(torch.uint8).cpu().tolist())


def _safe_decode_image(values: Tensor, *, label: str, max_bytes: int = 104857600):
    """Decode image bytes only after size and Pillow verification checks."""
    import io
    from PIL import Image, ImageFile, UnidentifiedImageError

    Image.MAX_IMAGE_PIXELS = 40_000_000
    ImageFile.LOAD_TRUNCATED_IMAGES = False
    data = _tensor_bytes(values)
    if not data:
        return None, f"{label}: empty bytes"
    if len(data) > max_bytes:
        return None, f"{label}: blocked {len(data)} bytes over safety limit"
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = (probe.format or "").upper()
            if fmt not in {"PNG", "JPEG", "BMP", "TIFF", "WEBP", "GIF", "PPM"}:
                return None, f"{label}: blocked unsupported format {fmt or 'unknown'}"
            probe.verify()
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            if img.width <= 0 or img.height <= 0:
                return None, f"{label}: invalid dimensions"
            if img.width * img.height > 40_000_000:
                return None, f"{label}: blocked oversized image {img.width}x{img.height}"
            return img.convert("RGB"), f"{label}: safe {fmt} {img.width}x{img.height} {len(data)} bytes"
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        return None, f"{label}: invalid image bytes ({exc.__class__.__name__})"


def _byte_raster_image(values: Tensor, *, note: str = "", width: int = 256, height: int = 256):
    """Render arbitrary model bytes as a viewable RGB image.

    The model often produces bytes that are not yet a valid PNG/JPEG/etc. That
    is still useful training signal, so this turns the raw byte stream itself
    into a stable raster preview instead of hiding it behind a text-only panel.
    """
    from PIL import Image, ImageDraw

    flat = values.detach().float().clamp(0.0, 1.0).cpu()
    target = width * height
    if flat.numel() == 0:
        flat = torch.full((target,), 0.5)
    elif flat.numel() < target:
        flat = F.interpolate(
            flat.view(1, 1, -1),
            size=target,
            mode="linear",
            align_corners=False,
        ).view(-1)
    else:
        flat = flat[:target]
    arr = flat.mul(255.0).round().to(torch.uint8).view(height, width).numpy()
    img = Image.fromarray(arr, mode="L").convert("RGB")
    if note:
        draw = ImageDraw.Draw(img)
        draw.rectangle((0, 0, width, 28), fill=(20, 20, 30))
        draw.text((6, 7), note[:36], fill=(190, 190, 220))
    return img


def _status_panel(text: str, width: int = 256, height: int = 256):
    """Small RGB panel used for non-byte status messages."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (width, height), color=(20, 20, 30))
    draw = ImageDraw.Draw(img)
    words = text.replace(":", ": ").split()
    lines: list[str] = []
    line = ""
    for word in words:
        trial = f"{line} {word}".strip()
        if len(trial) > 28:
            if line:
                lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    for y, line in enumerate(lines[:10]):
        draw.text((10, 12 + y * 18), line, fill=(190, 190, 220))
    return img


def _make_pair_pil_png(label: str, left_img, right_img, left_note: str, right_note: str) -> bytes:
    """Side-by-side PNG for actual decoded input/reconstruction pictures."""
    from PIL import Image, ImageDraw
    import io

    target_h = 256
    def fit(img):
        scale = target_h / max(1, img.height)
        w = max(1, int(img.width * scale))
        return img.resize((w, target_h), Image.Resampling.BILINEAR)

    left = fit(left_img)
    right = fit(right_img)
    gap = 8
    label_h = 24
    note_h = 44
    total_w = max(left.width + gap + right.width, 520)
    canvas = Image.new("RGB", (total_w, label_h + target_h + note_h), color=(20, 20, 30))
    draw = ImageDraw.Draw(canvas)
    draw.text((6, 4), label, fill=(180, 180, 220))
    canvas.paste(left, (0, label_h))
    canvas.paste(right, (left.width + gap, label_h))
    draw.text((4, label_h + target_h + 4), "ORIGINAL", fill=(140, 220, 140))
    draw.text((4, label_h + target_h + 22), left_note[:80], fill=(160, 190, 160))
    rx = left.width + gap + 4
    draw.text((rx, label_h + target_h + 4), "RECONSTRUCTION", fill=(140, 180, 255))
    draw.text((rx, label_h + target_h + 22), right_note[:80], fill=(160, 180, 220))
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def _make_overview_pil_png(label: str, pairs: list[tuple], cols: int = _OVERVIEW_COLS) -> bytes:
    """Overview grid for decoded picture pairs."""
    from PIL import Image, ImageDraw
    import io

    if not pairs:
        buf = io.BytesIO()
        Image.new("RGB", (1, 1)).save(buf, format="PNG")
        return buf.getvalue()
    thumb_h = 112
    gap = 4
    pad = 8
    header_h = 24
    cell_w = 256
    cell_h = thumb_h + 18
    rows = math.ceil(len(pairs) / cols)
    canvas = Image.new(
        "RGB",
        (cols * cell_w + (cols - 1) * pad, header_h + rows * cell_h + (rows - 1) * pad),
        color=(20, 20, 30),
    )
    draw = ImageDraw.Draw(canvas)
    draw.text((4, 4), label, fill=(180, 180, 220))

    def fit(img, max_w):
        scale = min(max_w / max(1, img.width), thumb_h / max(1, img.height))
        return img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.Resampling.BILINEAR)

    for idx, (left_img, right_img) in enumerate(pairs):
        col = idx % cols
        row = idx // cols
        x = col * (cell_w + pad)
        y = header_h + row * (cell_h + pad)
        left = fit(left_img, (cell_w - gap) // 2)
        right = fit(right_img, (cell_w - gap) // 2)
        canvas.paste(left, (x, y))
        canvas.paste(right, (x + (cell_w // 2) + gap, y))
        draw.text((x + 2, y + thumb_h + 2), "ORIG", fill=(140, 220, 140))
        draw.text((x + (cell_w // 2) + gap + 2, y + thumb_h + 2), "RECON", fill=(140, 180, 255))
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def _make_pair_png(
    label: str,
    left: Tensor,
    right: Tensor,
    scale: int = _PAIR_SCALE,
) -> bytes:
    """Individual side-by-side PNG: left=ORIGINAL, right=RECONSTRUCTION."""
    from PIL import Image, ImageDraw
    import io

    th = max(left.shape[1], right.shape[1]) * scale
    tw = max(left.shape[2], right.shape[2]) * scale

    left_pil  = _to_pil(left).resize((tw, th), Image.NEAREST)
    right_pil = _to_pil(right).resize((tw, th), Image.NEAREST)

    gap     = 6
    label_h = 22
    tag_h   = 18
    total_w = tw * 2 + gap
    total_h = th + label_h + tag_h

    canvas = Image.new("RGB", (total_w, total_h), color=(20, 20, 30))
    draw   = ImageDraw.Draw(canvas)
    draw.text((4, 3), label, fill=(180, 180, 220))
    canvas.paste(left_pil,  (0,        label_h))
    canvas.paste(right_pil, (tw + gap, label_h))
    draw.text((4,              label_h + th + 2), "ORIGINAL",       fill=(140, 220, 140))
    draw.text((tw + gap + 4,   label_h + th + 2), "RECONSTRUCTION", fill=(140, 180, 255))

    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def _make_overview_png(
    label: str,
    pairs: list[tuple[Tensor, Tensor]],
    scale: int = _PAIR_SCALE,
    cols: int = _OVERVIEW_COLS,
) -> bytes:
    """Overview grid PNG showing all N_VIZ pairs in a grid layout.

    Each cell is one ORIGINAL | RECONSTRUCTION pair. The grid is arranged
    `cols` cells wide so all samples fit in one image.

    Intention: the GUI displays this as the epoch thumbnail and main viewer
    image so the user sees every sample at a glance, not just sample_00.
    """
    from PIL import Image, ImageDraw
    import io

    if not pairs:
        buf = io.BytesIO()
        Image.new("RGB", (1, 1)).save(buf, format="PNG")
        return buf.getvalue()

    # Compute cell dimensions from the first pair.
    h = max(pairs[0][0].shape[1], pairs[0][1].shape[1])
    w = max(pairs[0][0].shape[2], pairs[0][1].shape[2])
    th, tw = h * scale, w * scale

    gap     = 4   # gap between left and right within a cell
    pad     = 6   # gap between cells
    cell_w  = tw * 2 + gap
    cell_h  = th
    tag_h   = 16
    header_h = 22

    rows = math.ceil(len(pairs) / cols)
    canvas_w = cols * cell_w + (cols - 1) * pad
    canvas_h = header_h + rows * (cell_h + tag_h) + (rows - 1) * pad

    canvas = Image.new("RGB", (canvas_w, canvas_h), color=(20, 20, 30))
    draw   = ImageDraw.Draw(canvas)
    draw.text((4, 3), label, fill=(180, 180, 220))

    for idx, (left, right) in enumerate(pairs):
        col = idx % cols
        row = idx // cols
        x = col * (cell_w + pad)
        y = header_h + row * (cell_h + tag_h + pad)

        left_pil  = _to_pil(left).resize((tw, th), Image.NEAREST)
        right_pil = _to_pil(right).resize((tw, th), Image.NEAREST)
        canvas.paste(left_pil,  (x,           y))
        canvas.paste(right_pil, (x + tw + gap, y))
        draw.text((x + 2,           y + th + 1), "ORIG", fill=(140, 220, 140))
        draw.text((x + tw + gap + 2, y + th + 1), "RECON", fill=(140, 180, 255))

    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def _pass_line_image(values: Tensor, *, pass_count: int, max_content_size: int, width: int = 512) -> Tensor:
    """Render a long 1D binary as smooth interleaved pass rows."""
    rows = []
    for pass_index in range(pass_count):
        line = values[pass_index::pass_count].float().clamp(0.0, 1.0)
        if line.numel() == 0:
            line = torch.full((1,), 0.5)
        if line.numel() < max_content_size:
            pad = torch.full((max_content_size - line.numel(),), 0.5)
            line = torch.cat([line, pad])
        elif line.numel() > max_content_size:
            line = F.interpolate(
                line.view(1, 1, -1),
                size=max_content_size,
                mode="linear",
                align_corners=False,
            ).view(-1)
        line = F.interpolate(
            line.view(1, 1, -1),
            size=width,
            mode="linear",
            align_corners=False,
        ).view(-1)
        rows.append(line)
    return torch.stack(rows).unsqueeze(0)


def _frame_with_pass(frame, pass_index: int, pass_count: int, max_content_size: int):
    from uhe.data.modalities import build_binary_frame

    total = len(frame.content_tensor)
    pass_length = max(1, math.ceil((total - pass_index) / pass_count))
    pass_content = frame.content_tensor[pass_index::pass_count]
    metadata = dict(frame.metadata_raw)
    metadata.update({
        "pass_index": float(pass_index),
        "pass_count": float(pass_count),
        "pass_start": float(pass_index),
        "pass_length": float(pass_length),
        "pass_stride": float(pass_count),
    })
    return build_binary_frame(frame.modality_name, metadata, pass_content, frame.content_shape)


def _render_reconstruction_pairs(
    model: "UHEModel",
    *,
    max_content_size: int,
    device: torch.device,
    data_root: str | None = None,
    custom_image_dirs: list[str] | None = None,
    limit: int | None = None,
    reconstruct_full_raw: bool = True,
) -> tuple[list[tuple], list[dict[str, str | int]]]:
    """Run fixed viz frames through a model and return displayable PIL pairs."""
    viz_frames = _get_viz_frames(
        data_root=data_root,
        custom_image_dirs=custom_image_dirs,
        max_content_size=max_content_size,
    )
    if limit is not None:
        viz_frames = viz_frames[:limit]

    pairs: list[tuple] = []
    safety_records: list[dict[str, str | int]] = []

    with torch.inference_mode():
        for i, (frame, content_shape) in enumerate(viz_frames):
            if len(content_shape) == 1:
                # Content target is now the DECODED IMAGE (pixels), so the model
                # output reshapes to the fitted (C, H, W) grid — no byte decode,
                # no multi-pass byte reassembly. Encoder INPUT is still the
                # bounded raw_binary (same bounding the trainer feeds).
                from uhe.data.modalities import pixel_target_from_bytes

                pass_frame = _frame_with_pass(frame, 0, 1, max_content_size)
                raw_batch = pass_frame.raw_binary.unsqueeze(0).to(device)
                _, _, cont_pred = model(raw_batch)
                if cont_pred.dim() == 3:
                    cont_pred = cont_pred[:, -1]   # final refinement pass
                cont_pred = cont_pred.squeeze(0).cpu()

                # Original side = the true decoded image (valid file bytes).
                input_pil, input_note = _safe_decode_image(frame.content_tensor, label="original")
                if input_pil is None:
                    input_pil = _byte_raster_image(frame.content_tensor, note="original bytes")

                # Reconstruction side = model pixels fitted to the same grid the
                # trainer targets, always renderable (no "invalid image bytes").
                fit = pixel_target_from_bytes(frame.content_tensor, max_content_size)
                if fit is not None:
                    _, _, shp = fit
                    c, h, w = shp["target_c"], shp["target_h"], shp["target_w"]
                    n = c * h * w
                    pred = cont_pred[:n]
                    if pred.numel() < n:
                        pred = torch.cat([pred, torch.full((n - pred.numel(),), 0.5)])
                    recon_pil = _to_pil(pred.reshape(c, h, w))
                    recon_note = f"reconstruction: pixel image {w}x{h}x{c}"
                else:
                    recon_pil = _byte_raster_image(cont_pred, note="reconstructed (no image target)")
                    recon_note = "reconstruction: no decodable original"
                safety_records.append({
                    "sample": i,
                    "original": input_note,
                    "reconstruction": recon_note,
                })
            else:
                c, h, w = content_shape
                n_pixels = c * h * w
                pass_frame = _frame_with_pass(frame, 0, 1, max_content_size)
                rb = pass_frame.raw_binary
                raw_batch = rb.unsqueeze(0).to(device)
                _, _, cont_pred = model(raw_batch)
                if cont_pred.dim() == 3:
                    cont_pred = cont_pred[:, -1]   # final refinement pass
                cont_pred = cont_pred.squeeze(0).cpu()

                input_flat = frame.content_tensor
                if input_flat.shape[0] < n_pixels:
                    padding = torch.full((n_pixels - input_flat.shape[0],), 0.5)
                    input_vis_full = torch.cat([input_flat, padding])
                else:
                    input_vis_full = input_flat[:n_pixels]

                if cont_pred.shape[0] < n_pixels:
                    padding = torch.full((n_pixels - cont_pred.shape[0],), 0.5)
                    pred_vis_full = torch.cat([cont_pred, padding])
                else:
                    pred_vis_full = cont_pred[:n_pixels]

                input_pil = _to_pil(input_vis_full.reshape(c, h, w))
                recon_pil = _to_pil(pred_vis_full.reshape(c, h, w))
                safety_records.append({
                    "sample": i,
                    "original": "tensor image display",
                    "reconstruction": "tensor image display",
                })
            pairs.append((input_pil, recon_pil))

    return pairs, safety_records


def save_live_reconstruction_preview(
    model: "UHEModel",
    run_dir: Path,
    *,
    label: str,
    max_content_size: int,
    device: torch.device,
    data_root: str | None = None,
    custom_image_dirs: list[str] | None = None,
    sample_count: int = 4,
) -> None:
    """Write a constantly-updated preview while training is still in progress."""
    samples_dir = run_dir / "samples"
    samples_dir.mkdir(parents=True, exist_ok=True)
    was_training = model.training
    model.eval()
    pairs, safety_records = _render_reconstruction_pairs(
        model,
        max_content_size=max_content_size,
        device=device,
        data_root=data_root,
        custom_image_dirs=custom_image_dirs,
        limit=sample_count,
        reconstruct_full_raw=False,
    )
    if was_training:
        model.train()

    (samples_dir / "latest_overview.png").write_bytes(
        _make_overview_pil_png(label, pairs, cols=max(1, min(sample_count, _OVERVIEW_COLS)))
    )
    (samples_dir / "latest_record.json").write_text(
        json.dumps({"label": label, "image_safety": safety_records}, indent=2),
        encoding="utf-8",
    )
    print(f"[viz-live] {label}: saved live preview -> {samples_dir}", flush=True)


def save_reconstruction_samples(
    model: "UHEModel",
    run_dir: Path,
    epoch: int,
    max_content_size: int,
    device: torch.device,
    metrics: dict | None = None,
    data_root: str | None = None,
    custom_image_dirs: list[str] | None = None,
) -> None:
    """Save input vs reconstruction PNG pairs and overview grid for this epoch.

    Creates:
        run_dir/samples/epoch_{epoch:04d}_sample_{i:02d}.png  (N_VIZ files)
            Side-by-side PNG: left = original, right = reconstruction.
        run_dir/samples/epoch_{epoch:04d}_overview.png
            Grid of all N_VIZ pairs -- used as thumbnail and main viewer image.
        run_dir/samples/epoch_{epoch:04d}_record.json
            Epoch metrics snapshot for the GUI history panel.

    Args:
        model:            Trained UHEModel (eval mode applied internally).
        run_dir:          Root run directory (samples/ created if needed).
        epoch:            Current epoch number.
        max_content_size: From decoder config.
        device:           Torch device.
        metrics:          Optional dict of metrics to include in the JSON record.
        data_root:        Path to the data directory for real image cache.
        custom_image_dirs: Paths to custom folders of images and files.
    """
    from uhe.data.modalities import NUM_MODALITIES, MAX_METADATA

    samples_dir = run_dir / "samples"
    # parents=True: run_dir/holo/samples and run_dir/tori/samples are created
    # lazily the first time viz runs — the intermediate dirs don't exist yet.
    # Intention: CLEAN — viz owns its own directory creation; the trainer
    # never needs to pre-create sample subdirs before calling this.
    samples_dir.mkdir(parents=True, exist_ok=True)

    was_training = model.training
    model.eval()

    m = metrics or {}
    content_pct = m.get("val_content_pct", 0.0) * 100
    label = (
        f"Epoch {epoch}  |  "
        f"content {content_pct:.1f}%  "
        f"modality {m.get('val_modality_acc', 0.0)*100:.0f}%  "
        f"meta {m.get('val_metadata_acc', 0.0)*100:.0f}%"
    )

    pairs, safety_records = _render_reconstruction_pairs(
        model,
        max_content_size=max_content_size,
        device=device,
        data_root=data_root,
        custom_image_dirs=custom_image_dirs,
    )

    for i, ((input_pil, recon_pil), safety) in enumerate(zip(pairs, safety_records)):
        png_bytes = _make_pair_pil_png(
            label,
            input_pil,
            recon_pil,
            str(safety["original"]),
            str(safety["reconstruction"]),
        )
        out_path = samples_dir / f"epoch_{epoch:04d}_sample_{i:02d}.png"
        out_path.write_bytes(png_bytes)

    if was_training:
        model.train()

    # Save overview grid (all pairs in one image).
    # Intention: the GUI uses this as the thumbnail and main viewer so the
    # user sees ALL samples at a glance rather than just sample_00.
    overview_bytes = _make_overview_pil_png(label, pairs)
    overview_path = samples_dir / f"epoch_{epoch:04d}_overview.png"
    overview_path.write_bytes(overview_bytes)

    # Metrics JSON record for the GUI history panel.
    record = {"epoch": epoch, "image_safety": safety_records, **(metrics or {})}
    record_path = samples_dir / f"epoch_{epoch:04d}_record.json"
    record_path.write_text(json.dumps(record, indent=2))

    print(f"[viz] epoch {epoch}: saved {len(pairs)} pairs + overview -> {samples_dir}", flush=True)
