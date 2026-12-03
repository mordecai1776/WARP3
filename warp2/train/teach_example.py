# WARP3/warp2/train/teach_example.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/teach_example.py
#  Used by   : warp2/train/finetune.py (LoRATrainer.train_epoch — one example
#              taught, as many pieces as it takes).
#  Uses      : warp2/train/answer_loss.py (pieces, weighted_loss); torch.
#  Description:
#    Teaches one example: each of its pieces is run forward, its answer-
#    weighted loss scaled by the example's own weight, and the gradient added.
#    Returns the example's plain (unweighted) loss, for the report.
#  User intention (Andrew): everything known is taught, each thing at its own
#    weight; a long answer is taught whole, in pieces (checks A2, A9,
#    2026-10-09).
# ============================================================================
"""One example, taught in its pieces."""
from __future__ import annotations

from warp2.train.answer_loss import pieces, weighted_loss


def teach_example(model, tokenize, prompt: str, answer: str, weight: float, length: int,
                  device, amp_dtype, use_cuda: bool, accumulate: int) -> float | None:
    """Teach one example; its plain loss averaged over its pieces, or None when it has none.

    Intention: the gradient of every piece is added before anything is
    stepped, so a split answer is one lesson, not several. `accumulate` is
    how many examples share one optimizer step; each one's part is divided by
    it so a step means the same however examples are grouped.
    """
    import torch
    parts = pieces(tokenize, prompt, answer, length)
    if not parts:
        return None
    plain = 0.0
    for ids, token_weights in parts:
        tensor = torch.as_tensor([ids], dtype=torch.long, device=device)
        with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_cuda):
            logits = model(input_ids=tensor).logits
        loss = weighted_loss(logits, tensor, token_weights)
        plain += float(loss.detach())
        ((loss * float(weight)) / (max(1, int(accumulate)) * len(parts))).backward()
    return plain / len(parts)
