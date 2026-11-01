# Path: APEX/UHE/src/uhe/twonet/viz.py
#
# Used by: trainer.py (save reconstruction samples), gui.py
# Uses:    uhe.data.modalities (pixel_target_from_bytes), PIL
#
# Description:
#   Render holo-vs-tori reconstruction samples for the two-network format. For a
#   few fixed images: decode the ORIGINAL image, run each model to get its pixel
#   reconstruction (reshaped to the fitted grid), and compose
#   [ORIGINAL | HOLO recon | TORI recon] into one PNG the GUI watches.
#
# User intention: the GUI still compares holo vs tori visually; this is the
#   image source for that comparison in the new format.

from __future__ import annotations

import io
from pathlib import Path

import torch
from torch import Tensor, nn

from uhe.data.modalities import pixel_target_from_bytes


def _to_pil(chw: Tensor):
    from PIL import Image
    t = chw.clamp(0, 1)
    c = t.shape[0]
    if c == 1:
        return Image.fromarray((t.squeeze(0).numpy() * 255).astype("uint8"), "L").convert("RGB")
    if c == 4:
        rgb, a = t[:3], t[3:4]
        t = (rgb * a + (1 - a)).clamp(0, 1)
    return Image.fromarray((t.permute(1, 2, 0).numpy() * 255).astype("uint8"), "RGB")


def _decode_original(file_bytes: Tensor):
    from PIL import Image
    try:
        data = (file_bytes.clamp(0, 1) * 255).round().to(torch.uint8).numpy().tobytes()
        im = Image.open(io.BytesIO(data)); im.load()
        return im.convert("RGB")
    except Exception:
        return None


def _recon_pil(model: nn.Module, file_bytes: Tensor, max_content_size: int, device):
    fit = pixel_target_from_bytes(file_bytes, max_content_size)
    if fit is None:
        return None
    _, _, shp = fit
    c, h, w = shp["target_c"], shp["target_h"], shp["target_w"]
    n = c * h * w
    with torch.inference_mode():
        out = model(file_bytes.unsqueeze(0).to(device)).squeeze(0).cpu()
    pred = out[:n]
    if pred.numel() < n:
        pred = torch.cat([pred, torch.full((n - pred.numel(),), 0.5)])
    return _to_pil(pred.reshape(c, h, w))


def save_samples(holo: nn.Module, tori: nn.Module, sample_bytes: list[Tensor],
                 run_dir: Path, epoch: int, max_content_size: int, device,
                 *, cell: int = 160) -> Path | None:
    """Compose [ORIGINAL | HOLO | TORI] rows for each sample into one PNG."""
    from PIL import Image
    rows = []
    for fb in sample_bytes:
        orig = _decode_original(fb)
        holo_r = _recon_pil(holo, fb, max_content_size, device)
        tori_r = _recon_pil(tori, fb, max_content_size, device)
        imgs = [im for im in (orig, holo_r, tori_r)]
        rows.append(imgs)
    if not rows:
        return None
    canvas = Image.new("RGB", (cell * 3, cell * len(rows)), (20, 20, 24))
    for r, imgs in enumerate(rows):
        for cidx, im in enumerate(imgs):
            if im is None:
                continue
            im = im.resize((cell, cell))
            canvas.paste(im, (cidx * cell, r * cell))
    samples_dir = run_dir / "samples"
    samples_dir.mkdir(parents=True, exist_ok=True)
    out = samples_dir / f"epoch_{epoch:04d}.png"
    canvas.save(out)
    canvas.save(samples_dir / "latest.png")
    return out
