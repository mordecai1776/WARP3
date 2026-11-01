# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/device.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/device.py
#  Used by   : train.py, regrade.py, deep.py (the startup banner).
#              Nothing in this project may pick a device any other way.
#  Uses      : torch (guarded).
#  Description:
#    Hardware accelerator and device allocation abstraction for training.
#    Resolves compute device by executing a real kernel, and announces the
#    compute hardware loudly at startup.
#  User intention (Andrew 2026-07-30): "does it run on the gpu and is the bat
#    ready to run"
# ============================================================================
from __future__ import annotations

import sys
from typing import Any

_RESOLVED: dict[str, Any] = {}


def probe(force: bool = False) -> dict[str, Any]:
    """Resolve the device by USING it. Cached unless forced.

    Returns a dict with `device`, `ok`, `name`, `reason` and, when CUDA is
    live, the total VRAM in GB.
    """
    if _RESOLVED:
        injected = _RESOLVED.get("device")
        if injected and injected not in ("cpu", "cuda"):
            return _RESOLVED
        if not force:
            return _RESOLVED

    out: dict[str, Any] = {
        "device": "cpu",
        "ok": False,
        "name": "cpu",
        "reason": "",
        "vram_gb": None,
        "torch": None,
    }
    try:
        import torch
    except Exception as exc:
        out["reason"] = f"torch will not import: {exc!r}"
        _RESOLVED.update(out)
        return _RESOLVED

    out["torch"] = getattr(torch, "__version__", "unknown")
    cuda_avail = False
    try:
        cuda_avail = bool(torch.cuda.is_available())
    except Exception:
        cuda_avail = False

    if not cuda_avail:
        tag = "+cpu" in str(out["torch"])
        out["reason"] = (
            f"torch {out['torch']} reports no CUDA device"
            + (" — this is a CPU-ONLY BUILD (+cpu). Reinstall the CUDA wheel."
               if tag else " — driver or device missing.")
        )
        _RESOLVED.update(out)
        return _RESOLVED

    try:
        a = torch.randn(64, 64, device="cuda")
        b = torch.randn(64, 64, device="cuda")
        c = float((a @ b).sum().item())
        if c != c:
            raise RuntimeError("matmul returned NaN")
        props = torch.cuda.get_device_properties(0)
        out.update(
            device="cuda",
            ok=True,
            name=str(props.name),
            vram_gb=round(float(props.total_memory) / 1e9, 1),
            reason="real matmul verified on device",
        )
    except Exception as exc:
        out["reason"] = (
            f"CUDA reported available but a real kernel FAILED: "
            f"{exc!r} — falling back to CPU"
        )
    _RESOLVED.update(out)
    return _RESOLVED


def resolve() -> str:
    """The device string every other module must use."""
    return str(probe()["device"])


def banner() -> str:
    """What the run prints about its own compute, at the top, every time."""
    got = probe()
    if got.get("ok") and got.get("device") == "cuda":
        return (
            f"  compute CUDA — {got.get('name')}, {got.get('vram_gb')} GB, "
            f"torch {got.get('torch')}\n"
            f"          {got.get('reason')}"
        )

    bar = "  " + "!" * 70
    reason = got.get("reason") or "No CUDA device available"
    return "\n".join([
        bar,
        "  RUNNING ON CPU — THIS IS NOT THE INTENDED COMPUTE",
        f"  {reason}",
        "  The registered budget is ~19 days on the GPU. On CPU it is months,",
        "  and the run will look perfectly healthy the entire time.",
        "  Stop now unless a CPU run is what you meant.",
        bar,
    ])
