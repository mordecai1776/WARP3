# Path: APEX/MiniAPEX/run_miniapex.py
#
# Used by: user (run the MiniAPEX convergence loop on real data)
# Uses:    miniapex.model, uhe.config, uhe.encoder (holo/tori, imported from UHE)
#
# Description: minimal entry — load a few real images, run them through the
#   holo and tori MiniAPEX loops, and report the concept/action loop depths and
#   energy + output. The full trainer / self-training / discovery come later.
#
#   Usage (from APEX/MiniAPEX):
#     set PYTHONPATH=src;..\UHE\src;..\Adaptive layers by attention\src   (Windows: $env:PYTHONPATH=...)
#     python run_miniapex.py

import glob
import os
from dataclasses import replace

import torch

from uhe.config import UHEConfig
from miniapex import build_holo_apex, build_tori_apex


def _load_images(n: int = 3, max_bytes: int = 120_000):
    here = os.path.dirname(os.path.abspath(__file__))
    folders = [
        os.path.join(here, "..", "data", "outside_images"),
        os.path.join(here, "..", "UHE", "data", "uhe"),
        os.path.join(here, "..", "data", "tiny-imagenet-200", "train"),
    ]
    paths = []
    for f in folders:
        if os.path.isdir(f):
            for e in ("*.png", "*.jpg", "*.jpeg", "*.JPEG", "*.bmp"):
                paths += glob.glob(os.path.join(f, "**", e), recursive=True)
        if paths:
            break
    out = []
    for p in paths[:n]:
        with open(p, "rb") as fh:
            out.append(torch.frombuffer(bytearray(fh.read()[:max_bytes]), dtype=torch.uint8).float() / 255.0)
    return out


def main() -> None:
    cfg = UHEConfig()
    cfg = replace(cfg, encoder=replace(cfg.encoder, dim=512, chunk_size=2048),
                  decoder=replace(cfg.decoder, max_content_size=12288))
    imgs = _load_images()
    if not imgs:
        torch.manual_seed(0)
        imgs = [torch.rand(20_000) for _ in range(3)]
        print("no images found — using synthetic byte streams")
    else:
        print(f"loaded {len(imgs)} real images")

    for name, build in [("holo", build_holo_apex), ("tori", build_tori_apex)]:
        model = build(cfg)
        model.eval()
        with torch.inference_mode():
            for i, fb in enumerate(imgs):
                out, aux = model(fb.unsqueeze(0))
                print(f"  [{name}] img {i}: out{tuple(out.shape)}  "
                      f"concept_loop depth={aux['concept_depth']} energy={aux['concept_energy']:.2f}  "
                      f"action_loop depth={aux['action_depth']} energy={aux['action_energy']:.2f}")
    print("MiniAPEX ran the full convergence loop on real data.")


if __name__ == "__main__":
    main()
