# WARP3/warp2/models/sizing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/sizing.py
#  Used by   : warp2/run.py `machine size|probe`; future direct-weight backend.
#  Uses      : warp2/settings.py; stdlib json, math, pathlib. Torch is optional
#              and imported only by `probe_cuda` when no test double is given.
#  Description:
#    Sizes the checkpoint and the actual requested sequence before loading it,
#    reports the KV share separately, and says whether the available GPU fits.
#  User intention (Andrew):
#    "GPU is the primary compute target; CPU is last-resort fallback." Never
#    let a model quietly crawl on CPU while the record calls it a generation.
# ============================================================================
from __future__ import annotations

import json
import math
from pathlib import Path

from warp2.settings import fraction, number


# Measured by WARP on this fleet at 1,024, 2,048 and 4,096 tokens. They remain
# settings because another architecture or attention implementation can have a
# different curve; what matters is that the number is visible and replaceable.
LINEAR_MB = fraction("WARP3_MODEL_ACTIVATION_LINEAR", 0.170, minimum=0.0)
QUADRATIC_MB = fraction("WARP3_MODEL_ACTIVATION_QUADRATIC", 1.403e-4, minimum=0.0)
CUDA_CONTEXT_MB = number("WARP3_MODEL_CUDA_CONTEXT_MB", 400, minimum=0)
KV_DTYPE_BYTES = number("WARP3_MODEL_KV_DTYPE_BYTES", 2, minimum=1)

_WEIGHTS = (".safetensors", ".bin", ".pt", ".pth", ".gguf")


def checkpoint_bytes(checkpoint: Path) -> int:
    """Bytes that must be seated for this exact checkpoint, or zero.

    Intention: read disk, not a parameter-count label. A file means that file;
    a directory with a safetensors index means exactly its named shards; only
    an unindexed directory falls back to all recognised weight files. This
    avoids counting two formats or an old sibling checkpoint as one model.
    """
    checkpoint = Path(checkpoint)
    if checkpoint.is_file():
        return checkpoint.stat().st_size if checkpoint.suffix.lower() in _WEIGHTS else 0
    if not checkpoint.is_dir():
        return 0
    indexed = _indexed_shards(checkpoint)
    paths = indexed or sorted(path for path in checkpoint.rglob("*")
                              if path.is_file() and path.suffix.lower() in _WEIGHTS)
    total = 0
    for path in paths:
        try:
            total += path.stat().st_size
        except OSError:
            return 0
    return total


def kv_cache_bytes(checkpoint: Path, tokens: int) -> int:
    """Full K+V cache bytes for the language decoder at this sequence length.

    Intention: expose this component even though the measured activation curve
    already includes it. Reporting it explains a refusal; adding it a second
    time would overstate the requirement and reject checkpoints that fit.
    """
    config = _config(Path(checkpoint))
    layers = _integer(config, "num_hidden_layers", "n_layer")
    hidden = _integer(config, "hidden_size", "n_embd")
    heads = _integer(config, "num_attention_heads", "n_head")
    kv_heads = _integer(config, "num_key_value_heads", "num_kv_heads") or heads
    head_dim = _integer(config, "head_dim") or (hidden // heads if heads and hidden else 0)
    if not (layers and kv_heads and head_dim):
        return 0
    return 2 * layers * kv_heads * head_dim * max(0, int(tokens)) * int(KV_DTYPE_BYTES)


def activation_mb(tokens: int) -> int:
    """Measured non-weight GPU memory for the requested sequence.

    Intention: use prompt plus allowed output, not the checkpoint's nominal
    maximum context. Reserving a window nobody fills refused WARP's whole fleet;
    ignoring the quadratic prefill term let long prompts spill into host RAM.
    """
    count = max(0, int(tokens))
    return int(float(LINEAR_MB) * count + float(QUADRATIC_MB) * count * count)


def required_vram_mb(checkpoint: Path, tokens: int) -> int:
    """GPU memory required by these weights and this sequence, or zero unknown."""
    weights = checkpoint_bytes(Path(checkpoint))
    if weights <= 0:
        return 0
    weight_mb = math.ceil(weights / (1024 * 1024))
    return int(weight_mb + activation_mb(tokens) + int(CUDA_CONTEXT_MB))


def affordable_tokens(checkpoint: Path, free_vram_mb: int) -> int:
    """Longest sequence affordable under the same sizing equation.

    Intention: a refusal must say what WOULD fit. WARP once refused a 6,318
    token prompt correctly and produced nothing, even though a shorter prompt
    could run; the inverse turns that dead end into an actionable bound.
    """
    weights = checkpoint_bytes(Path(checkpoint))
    if weights <= 0:
        return 0
    budget = int(free_vram_mb) - math.ceil(weights / (1024 * 1024)) - int(CUDA_CONTEXT_MB)
    if budget <= 0:
        return 0
    linear, quadratic = float(LINEAR_MB), float(QUADRATIC_MB)
    if quadratic <= 0:
        return max(0, int(budget / linear)) if linear > 0 else 0
    return max(0, int((-linear + math.sqrt(linear * linear + 4 * quadratic * budget))
                      / (2 * quadratic)))


def probe_cuda(torch_module=None) -> dict:
    """Prove that CUDA can launch a kernel, and report free/total memory.

    Intention: `is_available()` is not proof that the installed wheel carries
    a kernel for this GPU. The tiny matmul is the same boundary the real load
    will cross. Missing torch and CPU-only are ordinary, named outcomes.
    """
    if torch_module is None:
        try:
            import torch as torch_module  # type: ignore
        except ImportError:
            return {"usable": False, "status": "torch_unavailable",
                    "free_vram_mb": 0, "total_vram_mb": 0}
    cuda = getattr(torch_module, "cuda", None)
    if cuda is None or not cuda.is_available():
        return {"usable": False, "status": "no_cuda_device",
                "free_vram_mb": 0, "total_vram_mb": 0}
    try:
        one = torch_module.ones((8, 8), device="cuda")
        two = one @ one
        cuda.synchronize()
        _ = two.cpu()
        free, total = cuda.mem_get_info()
        name = cuda.get_device_name(0) if hasattr(cuda, "get_device_name") else "CUDA"
        return {"usable": True, "status": "cuda_ready", "device": str(name),
                "free_vram_mb": int(free // (1024 * 1024)),
                "total_vram_mb": int(total // (1024 * 1024))}
    except Exception as exc:
        return {"usable": False, "status": "cuda_kernel_failed",
                "reason": f"{type(exc).__name__}: {str(exc)[:160]}",
                "free_vram_mb": 0, "total_vram_mb": 0}


def plan(checkpoint: Path, tokens: int, free_vram_mb: int | None = None,
         torch_module=None, allow_cpu: bool = False) -> dict:
    """Where this checkpoint may run, with every input to the decision.

    Intention: three answers, not a flag — GPU, explicitly degraded CPU, or
    refused. Unknown weight size is also named and never treated as zero cost.
    A supplied free-memory value makes planning testable and usable by a remote
    runner that reports its own memory without installing torch here.
    """
    checkpoint = Path(checkpoint)
    observed = (probe_cuda(torch_module) if free_vram_mb is None else
                {"usable": True, "status": "reported_by_runner",
                 "free_vram_mb": int(free_vram_mb), "total_vram_mb": 0})
    weights = checkpoint_bytes(checkpoint)
    needed = required_vram_mb(checkpoint, tokens)
    free = int(observed.get("free_vram_mb") or 0)
    report = {
        "checkpoint": str(checkpoint), "tokens": int(tokens),
        "weights_bytes": weights,
        "weights_mb": math.ceil(weights / (1024 * 1024)) if weights else 0,
        "activation_mb": activation_mb(tokens),
        "kv_cache_mb": math.ceil(kv_cache_bytes(checkpoint, tokens) / (1024 * 1024)),
        "required_vram_mb": needed, "free_vram_mb": free,
        "affordable_tokens": affordable_tokens(checkpoint, free) if free else 0,
        "probe": observed, "device": "", "fits": False, "degraded": False,
        "reason": "",
    }
    if not weights:
        report["reason"] = "checkpoint weights could not be sized"
        return report
    if observed.get("usable") and free >= needed:
        report.update({"device": "cuda", "fits": True, "reason": "fits"})
        return report
    if allow_cpu:
        report.update({"device": "cpu", "fits": True, "degraded": True,
                       "reason": ("CUDA unavailable; CPU fallback explicitly allowed"
                                  if not observed.get("usable") else
                                  "insufficient VRAM; CPU fallback explicitly allowed")})
        return report
    report["reason"] = (str(observed.get("status") or "CUDA unavailable")
                        if not observed.get("usable") else "insufficient_vram")
    return report


# Intention: honour a sharded checkpoint's own index. This is the one source
# that says which of several weight-looking files actually comprise the model.
def _indexed_shards(folder: Path) -> list[Path]:
    for name in ("model.safetensors.index.json", "pytorch_model.bin.index.json"):
        path = folder / name
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            names = sorted(set((data.get("weight_map") or {}).values()))
            shards = [folder / str(one) for one in names]
            return shards if shards and all(one.is_file() for one in shards) else []
        except (OSError, ValueError, AttributeError):
            return []
    return []


# Intention: multimodal configs put the language decoder under `text_config`.
# KV memory belongs to that decoder, so the outer image model is not the answer.
def _config(checkpoint: Path) -> dict:
    folder = checkpoint if checkpoint.is_dir() else checkpoint.parent
    try:
        data = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    nested = data.get("text_config")
    return {**data, **nested} if isinstance(nested, dict) else data


# Intention: architecture families use different names for the same integer;
# aliases are read in one place so every formula cannot disagree about them.
def _integer(config: dict, *names: str) -> int:
    for name in names:
        try:
            value = int(config.get(name) or 0)
        except (TypeError, ValueError):
            value = 0
        if value > 0:
            return value
    return 0
