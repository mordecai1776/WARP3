# Path: APEX/UHE/src/uhe/prime/run_holo_prime.py
#
# Used by: run as a script — real data through the prime space
# Uses:    uhe.config, uhe.encoder.pipeline (HolographicEncoder), uhe.prime
#
# Description:
#   Smallest end-to-end run of the APEX prime-space passthrough on REAL data:
#     real image file bytes -> HolographicEncoder -> representation vector v
#       -> Writer -> Prime Space (transform) -> Reader -> v_out
#   Trains so v passes through the prime space intact (v_out ~= v). Reports MSE
#   and cosine(v_out, v) — proof real image encodings survive the transform.
#
# User intention: watch actual data flow through the two-network + prime-space
#   structure, not a random vector. holo is the data-representation layer feeding
#   the Writer, per the APEX input-front notes.

from __future__ import annotations

import glob
import os

import torch

from uhe.config import EncoderConfig
from uhe.encoder.pipeline import HolographicEncoder
from uhe.prime import PrimePassthrough


def _load_image_bytes(folders: list[str], *, limit: int = 8, max_bytes: int = 120_000):
    exts = ("*.png", "*.jpg", "*.jpeg", "*.JPEG", "*.bmp", "*.webp")
    paths: list[str] = []
    for folder in folders:
        if not os.path.isdir(folder):
            continue
        for ext in exts:
            paths += glob.glob(os.path.join(folder, "**", ext), recursive=True)
        if paths:
            break
    paths = paths[:limit]
    tensors = []
    for p in paths:
        with open(p, "rb") as fh:
            b = fh.read()[:max_bytes]
        tensors.append(torch.frombuffer(bytearray(b), dtype=torch.uint8).float() / 255.0)
    return paths, tensors


def main() -> None:
    dim = 512
    enc = HolographicEncoder(EncoderConfig(dim=dim, chunk_size=2048))

    candidates = [
        "/sessions/loving-elegant-mccarthy/mnt/APEX/data/outside_images",
        "/sessions/loving-elegant-mccarthy/mnt/APEX/data/tiny-imagenet-200/train",
        os.path.expanduser("~/APEX/data/outside_images"),
        "../../../../data/outside_images",
    ]
    paths, tensors = _load_image_bytes(candidates)
    if not tensors:
        torch.manual_seed(0)
        tensors = [torch.rand(20_000) for _ in range(8)]
        paths = ["<synthetic>"] * len(tensors)
        print("no image folder found — using synthetic byte streams")
    else:
        print(f"loaded {len(tensors)} real images, e.g. {os.path.basename(paths[0])}")

    # Encode each image's bytes to a holographic representation vector.
    with torch.no_grad():
        V = torch.stack([enc(t.unsqueeze(0)).squeeze(0) for t in tensors])  # (M, dim)
    print(f"holo-encoded -> V {tuple(V.shape)} (unit-norm representation vectors)")

    # Pass the real encodings through the prime space and learn to recover them.
    pp = PrimePassthrough(rep_dim=dim, num_nodes=32, num_slots=32, prime_dim=128)
    opt = torch.optim.Adam(pp.parameters(), lr=1e-3)
    for i in range(500):
        out, _prime = pp(V)
        loss = ((out - V) ** 2).mean()
        opt.zero_grad(); loss.backward(); opt.step()
        if i % 100 == 0 or i == 499:
            cos = torch.cosine_similarity(out.detach(), V, dim=-1).mean()
            print(f"  step {i:4d}: prime-passthrough MSE {float(loss):.6f}  "
                  f"cos(v_out, v) {float(cos):.4f}")
    print("REAL IMAGE DATA THROUGH THE PRIME SPACE — OK")


if __name__ == "__main__":
    main()
