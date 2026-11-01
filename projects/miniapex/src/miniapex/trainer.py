# Path: APEX/MiniAPEX/src/miniapex/trainer.py
# Used by: run_train.py, gui.py
# Uses:    model.py, viz.py, uhe.data.dataset (build_dataloaders), uhe.config
# Description: train holo + tori ApexLoop on reconstruction; log PSNR AND the
#   convergence-loop stats (concept/action depth + energy) every epoch; save
#   every model every batch; write recon samples + a live progress feed.

from __future__ import annotations

import glob
import json
import math
import os
from pathlib import Path

import torch
from torch import Tensor, nn
from torch.optim import AdamW

from uhe.config import UHEConfig
from uhe.data.dataset import build_dataloaders
from miniapex.model import build_holo_apex, build_tori_apex
from miniapex.viz import save_samples


def _psnr(mse: float) -> float:
    return 99.0 if mse <= 1e-12 else float(10.0 * math.log10(1.0 / mse))


def recon_loss(pred: Tensor, tgt: Tensor, mask: Tensor, l1w: float = 0.5):
    m = mask.float(); n = m.sum().clamp(min=1.0); d = pred - tgt
    return ((d ** 2) * m).sum() / n + l1w * (d.abs() * m).sum() / n, float(((d ** 2) * m).sum() / n)


def run_epoch(model: nn.Module, loader, optimizer, device, *, save_path: Path | None = None) -> dict:
    is_train = optimizer is not None
    model.train(is_train)
    agg = {"mse": 0.0, "concept_depth": 0.0, "action_depth": 0.0,
           "concept_energy": 0.0, "action_energy": 0.0, "num_proposals": 0.0}
    nb = 0
    ctx = torch.enable_grad() if is_train else torch.inference_mode()
    with ctx:
        for raw, _mod, _meta, cont, cmask in loader:
            raw = raw.to(device); cont = cont.to(device); cmask = cmask.to(device)
            if is_train:
                optimizer.zero_grad(set_to_none=True)
            out, aux = model(raw)
            loss, mse = recon_loss(out, cont, cmask)
            if is_train:
                loss.backward(); optimizer.step()
                if save_path is not None:
                    torch.save({"model_state": model.state_dict()}, save_path)
            agg["mse"] += mse
            for k in ("concept_depth", "action_depth", "concept_energy", "action_energy", "num_proposals"):
                agg[k] += float(aux[k])
            nb += 1
    n = max(nb, 1)
    res = {k: v / n for k, v in agg.items()}
    res["psnr"] = _psnr(res["mse"])
    return res


def _load_samples(config: UHEConfig, n: int = 3, max_bytes: int = 120_000):
    here = os.path.dirname(os.path.abspath(__file__))
    folders = [getattr(config.data, "root", ""),
               *(getattr(config.data, "custom_image_dirs", None) or []),
               os.path.join(here, "..", "..", "..", "data", "outside_images")]
    paths = []
    for f in folders:
        if f and os.path.isdir(f):
            for e in ("*.png", "*.jpg", "*.jpeg", "*.JPEG", "*.bmp"):
                paths += glob.glob(os.path.join(f, "**", e), recursive=True)
        if paths:
            break
    out = []
    for p in paths[:n]:
        with open(p, "rb") as fh:
            out.append(torch.frombuffer(bytearray(fh.read()[:max_bytes]), dtype=torch.uint8).float() / 255.0)
    return out


def train(config: UHEConfig, run_dir: Path, epochs: int = 50) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    holo = build_holo_apex(config).to(device)
    tori = build_tori_apex(config).to(device)
    h_opt = AdamW(holo.parameters(), lr=config.train.learning_rate)
    t_opt = AdamW(tori.parameters(), lr=config.train.learning_rate)
    samples = _load_samples(config)
    best = {"holo": -1.0, "tori": -1.0}
    print(f"[miniapex] device={device} epochs={epochs} run_dir={run_dir}", flush=True)
    for epoch in range(1, epochs + 1):
        tr, _ = build_dataloaders(data_config=config.data, decoder_config=config.decoder,
                                  seed=config.seed, epoch=epoch)
        run_epoch(holo, tr, h_opt, device, save_path=run_dir / "holo_latest.pt")
        tr, va = build_dataloaders(data_config=config.data, decoder_config=config.decoder,
                                   seed=config.seed, epoch=epoch)
        run_epoch(tori, tr, t_opt, device, save_path=run_dir / "tori_latest.pt")
        hv = run_epoch(holo, va, None, device)
        tv = run_epoch(tori, va, None, device)
        for k, v, mdl in [("holo", hv, holo), ("tori", tv, tori)]:
            if v["psnr"] > best[k]:
                best[k] = v["psnr"]
                torch.save({"epoch": epoch, "model_state": mdl.state_dict()}, run_dir / f"{k}_best.pt")
        row = {"epoch": epoch, "holo": hv, "tori": tv}
        with open(run_dir / "compare.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        with open(run_dir / "progress.json", "w", encoding="utf-8") as fh:
            json.dump({"epoch": epoch, "epochs": epochs, **row,
                       "best_holo": best["holo"], "best_tori": best["tori"]}, fh)
        if samples:
            try:
                save_samples(holo, tori, samples, run_dir, epoch, config.decoder.max_content_size, device)
            except Exception as exc:
                print(f"[miniapex] sample save skipped: {exc}", flush=True)
        print(f"[ep {epoch:3d}/{epochs}] holo {hv['psnr']:.2f}dB (c-depth {hv['concept_depth']:.1f} "
              f"a-depth {hv['action_depth']:.1f}) | tori {tv['psnr']:.2f}dB "
              f"(c-depth {tv['concept_depth']:.1f} a-depth {tv['action_depth']:.1f})", flush=True)
