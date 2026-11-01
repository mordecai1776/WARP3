# Path: APEX/MiniAPEX/src/miniapex/viz.py
# Used by: trainer.py, gui.py
# Uses:    uhe.data.modalities (pixel_target_from_bytes), PIL
# Description: compose [ORIGINAL | HOLO | TORI] reconstruction panels for the GUI.
#   The ApexLoop returns (out, aux); we render `out` reshaped to the fitted grid.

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


def _decode_original(fb: Tensor):
    from PIL import Image
    try:
        data = (fb.clamp(0, 1) * 255).round().to(torch.uint8).numpy().tobytes()
        im = Image.open(io.BytesIO(data)); im.load()
        return im.convert("RGB")
    except Exception:
        return None


def _recon_pil(model: nn.Module, fb: Tensor, max_content_size: int, device):
    fit = pixel_target_from_bytes(fb, max_content_size)
    if fit is None:
        return None
    _, _, shp = fit
    c, h, w = shp["target_c"], shp["target_h"], shp["target_w"]
    n = c * h * w
    with torch.inference_mode():
        out, _aux = model(fb.unsqueeze(0).to(device))
    pred = out.squeeze(0).cpu()[:n]
    if pred.numel() < n:
        pred = torch.cat([pred, torch.full((n - pred.numel(),), 0.5)])
    return _to_pil(pred.reshape(c, h, w))


def save_samples(holo, tori, sample_bytes: list[Tensor], run_dir: Path, epoch: int,
                 max_content_size: int, device, *, cell: int = 160) -> Path | None:
    from PIL import Image
    rows = [[_decode_original(fb),
             _recon_pil(holo, fb, max_content_size, device),
             _recon_pil(tori, fb, max_content_size, device)] for fb in sample_bytes]
    if not rows:
        return None
    canvas = Image.new("RGB", (cell * 3, cell * len(rows)), (18, 18, 22))
    for r, imgs in enumerate(rows):
        for c, im in enumerate(imgs):
            if im is not None:
                canvas.paste(im.resize((cell, cell)), (c * cell, r * cell))
    out_dir = run_dir / "samples"; out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"epoch_{epoch:04d}.png"
    canvas.save(p); canvas.save(out_dir / "latest.png")
    return p
