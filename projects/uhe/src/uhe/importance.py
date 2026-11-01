from __future__ import annotations

import torch
from torch import Tensor, nn


def encoder_importance_map(model: nn.Module, raw_binary: Tensor, chunk_size: int | None = None) -> Tensor:
    """Return a normalised per-position importance map for a UHE-style model.

    This is a feedback hook for later training stages. It works for both:
      - HOLO: encoder.attention.scores(...)
      - TORI: encoder.meta.attention_scores(...)

    The map is computed in chunks so long binary pass lines can be inspected
    without materialising unnecessary intermediate tensors.
    """
    encoder = getattr(model, "encoder", model)
    if raw_binary.dim() == 1:
        flat = raw_binary.unsqueeze(0)
    else:
        flat = raw_binary.reshape(raw_binary.shape[0], -1)
    flat = flat.clamp(0.0, 1.0)
    step = int(chunk_size or getattr(getattr(encoder, "_config", None), "chunk_size", 512))

    score_chunks: list[Tensor] = []
    total = torch.zeros(flat.shape[0], 1, device=flat.device, dtype=torch.float32)
    with torch.no_grad():
        for start in range(0, flat.shape[1], step):
            scores = _score_chunk(encoder, flat[:, start:start + step])
            score_chunks.append(scores)
            total = total + scores.sum(dim=1, keepdim=True)
        weights = torch.cat(score_chunks, dim=1)
        return weights / total.clamp(min=1e-8)


def _score_chunk(encoder: nn.Module, values: Tensor) -> Tensor:
    if hasattr(encoder, "meta") and hasattr(encoder.meta, "attention_scores"):
        return encoder.meta.attention_scores(values)
    if hasattr(encoder, "attention") and hasattr(encoder.attention, "scores"):
        return encoder.attention.scores(values)
    raise TypeError(f"Model encoder {type(encoder).__name__} does not expose importance scores.")
