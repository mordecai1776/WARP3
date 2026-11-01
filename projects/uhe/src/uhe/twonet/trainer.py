# Path: APEX/UHE/src/uhe/twonet/trainer.py
#
# Used by: run_twonet.py, gui.py
# Uses:    model.py, viz.py, uhe.data.dataset (build_dataloaders), uhe.config
#
# Description:
#   Clean holo-vs-tori trainer for the two-network writer/reader format. Trains a
#   holo WRModel and a tori WRModel on the SAME data each epoch, on pixel
#   reconstruction (masked MSE + L1), compares them by PSNR, saves every model
#   every batch, and writes reconstruction samples + a live progress feed the GUI
#   watches. No prime space, no PopUpGraph decoder, no recurrence, no overseer.
#
# User intention (2026-06-03): the program stays a holo-vs-tori test in the new
#   two-network format; save every model every batch; fixed val set.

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
from uhe.twonet.model import build_holo_wr, build_tori_wr
from uhe.twonet.viz import save_samples


def _psnr(mse: float) -> float:
    return 99.0 if mse <= 1e-12 else float(10.0 * math.log10(1.0 / mse))


def reconstruction_loss(pred: Tensor, tgt: Tensor, mask: Tensor,
                        l1_weight: float = 0.5) -> tuple[Tensor, float, float]:
    """Masked MSE + L1 on real pixel positions. Returns (loss, mse, l1)."""
    m = mask.float()
    n = m.sum().clamp(min=1.0)
    d = pred - tgt
    mse = ((d ** 2) * m).sum() / n
    l1 = (d.abs() * m).sum() / n
    return mse + l1_weight * l1, float(mse.detach()), float(l1.detach())


def run_epoch(model: nn.Module, loader, optimizer, device: torch.device,
              *, save_path: Path | None = None) -> dict:
    """One epoch for one model. Saves weights every batch when save_path given."""
    is_train = optimizer is not None
    model.train(is_train)
    tot_mse = 0.0
    nb = 0
    ctx = torch.enable_grad() if is_train else torch.inference_mode()
    with ctx:
        for raw, _mod, _meta, cont, cmask in loader:
            raw = raw.to(device); cont = cont.to(device); cmask = cmask.to(device)
            if is_train:
                optimizer.zero_grad(set_to_none=True)
            pred = model(raw)
            loss, mse, _l1 = reconstruction_loss(pred, cont, cmask)
            if is_train:
                loss.backward()
                optimizer.step()
                if save_path is not None:          # save every batch (durability)
                    torch.save({"model_state": model.state_dict()}, save_path)
            tot_mse += mse
            nb += 1
    mean_mse = tot_mse / max(nb, 1)
    return {"mse": mean_mse, "psnr": _psnr(mean_mse), "batches": nb}


def _load_sample_bytes(config: UHEConfig, n: int = 3, max_bytes: int = 120_000) -> list[Tensor]:
    """A few fixed real images (byte tensors) for the GUI's recon panels."""
    folders = [
        getattr(config.data, "root", ""),
        *(getattr(config.data, "custom_image_dirs", None) or []),
        "/sessions/loving-elegant-mccarthy/mnt/APEX/data/outside_images",
        os.path.join(os.path.dirname(getattr(config.data, "root", "") or "."), "outside_images"),
    ]
    exts = ("*.png", "*.jpg", "*.jpeg", "*.JPEG", "*.bmp")
    paths: list[str] = []
    for f in folders:
        if f and os.path.isdir(f):
            for e in exts:
                paths += glob.glob(os.path.join(f, "**", e), recursive=True)
        if paths:
            break
    out = []
    for p in paths[:n]:
        with open(p, "rb") as fh:
            out.append(torch.frombuffer(bytearray(fh.read()[:max_bytes]), dtype=torch.uint8).float() / 255.0)
    return out


def train(config: UHEConfig, run_dir: Path, epochs: int = 50) -> None:
    """Alternating holo/tori training in the two-network format."""
    run_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    holo = build_holo_wr(config).to(device)
    tori = build_tori_wr(config).to(device)
    holo_opt = AdamW(holo.parameters(), lr=config.train.learning_rate)
    tori_opt = AdamW(tori.parameters(), lr=config.train.learning_rate)
    samples = _load_sample_bytes(config)
    best = {"holo": -1.0, "tori": -1.0}
    compare = run_dir / "compare.jsonl"
    for epoch in range(1, epochs + 1):
        tr, _ = build_dataloaders(data_config=config.data, decoder_config=config.decoder,
                                  seed=config.seed, epoch=epoch)
        run_epoch(holo, tr, holo_opt, device, save_path=run_dir / "holo_latest.pt")
        tr, va = build_dataloaders(data_config=config.data, decoder_config=config.decoder,
                                   seed=config.seed, epoch=epoch)
        run_epoch(tori, tr, tori_opt, device, save_path=run_dir / "tori_latest.pt")
        hv = run_epoch(holo, va, None, device)
        tv = run_epoch(tori, va, None, device)
        for k, v, mdl in [("holo", hv, holo), ("tori", tv, tori)]:
            if v["psnr"] > best[k]:
                best[k] = v["psnr"]
                torch.save({"epoch": epoch, "model_state": mdl.state_dict()},
                           run_dir / f"{k}_best.pt")
        row = {"epoch": epoch, "holo_psnr": hv["psnr"], "tori_psnr": tv["psnr"],
               "holo_mse": hv["mse"], "tori_mse": tv["mse"],
               "tori_minus_holo_psnr": tv["psnr"] - hv["psnr"]}
        with open(compare, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        with open(run_dir / "progress.json", "w", encoding="utf-8") as fh:
            json.dump({"epoch": epoch, "epochs": epochs, **row,
                       "best_holo": best["holo"], "best_tori": best["tori"]}, fh)
        if samples:
            try:
                save_samples(holo, tori, samples, run_dir, epoch,
                             config.decoder.max_content_size, device)
            except Exception as exc:
                print(f"[twonet] sample save skipped: {exc}", flush=True)
        print(f"[ep {epoch:3d}/{epochs}] holo {hv['psnr']:.2f} dB | tori {tv['psnr']:.2f} dB"
              f" | tori-holo {row['tori_minus_holo_psnr']:+.2f} dB", flush=True)
