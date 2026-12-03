# WARP3/warp2/train/answer_loss.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/answer_loss.py
#  Used by   : warp2/train/finetune.py (LoRATrainer.train_epoch — what one
#              example is taught as, and the loss it is taught with).
#  Uses      : warp2/settings.py (fraction); torch (only in `weighted_loss`).
#  Description:
#    One training example as the pieces it is taught in, and the loss over
#    them. The answer is what is learned; the prompt's tokens count only a
#    little. An example longer than the room is split into pieces, each with
#    the end of the prompt before it, instead of being cut off.
#  User intention (Andrew): train on the verified answer; a failed answer that
#    a "judge it" row shows in its prompt is never taught as something to
#    copy. Found 2026-10-09 (check A9): the loss covered every token, prompt
#    included, and every row was cut at 1024 tokens from the right, so long
#    answers lost their endings.
#  Research: Huerta-Enochian and Ko 2024, "Instruction Fine-Tuning: Does
#    Prompt Loss Matter?" (arXiv 2401.13586) — a small non-zero prompt loss
#    weight beat both 0 and 1 for short answers.
# ============================================================================
"""What an example is taught as: answer-weighted pieces, and their loss."""
from __future__ import annotations

from warp2.settings import fraction

# Intention: how much a prompt token counts against an answer token (1.0).
# Small and not zero, after arXiv 2401.13586; a setting so it can be changed
# and measured, never a reason the answer goes unlearned.
PROMPT_SHARE = min(1.0, fraction("WARP3_PROMPT_LOSS_WEIGHT", 0.1, minimum=0.0))

# Intention: the chat shape every row is taught in (Qwen's), split where the
# answer starts so the two halves can be weighted apart.
OPEN_USER = "<|im_start|>user\n"
TURN = "<|im_end|>\n<|im_start|>assistant\n"
CLOSE = "<|im_end|>"


def chat_parts(instruction: str, response: str) -> tuple:
    """Intention: (prompt text, answer text) — the answer carries its own end mark, so ending is learned too."""
    return OPEN_USER + str(instruction or "") + TURN, str(response or "") + CLOSE


def pieces(tokenize, prompt: str, answer: str, length: int, share: float = None) -> list:
    """The (token ids, token weights) pieces one example is taught in.

    Intention: SPLIT, NEVER CUT. Prompt and answer fit in `length`: one piece.
    Otherwise the answer is taken in turn, each part after the last quarter
    of the room's worth of the prompt, so every answer token is taught with
    some of what asked for it. Prompt tokens weigh `share`, answer tokens 1.
    """
    share = PROMPT_SHARE if share is None else float(share)
    length = max(2, int(length))
    asked, said = list(tokenize(prompt)), list(tokenize(answer))
    if len(asked) + len(said) <= length:
        return [(asked + said, [share] * len(asked) + [1.0] * len(said))]
    context = min(len(asked), max(1, length // 4))
    room = length - context
    head = asked[-context:] if context else []
    return [(head + said[start:start + room], [share] * len(head) + [1.0] * len(said[start:start + room]))
            for start in range(0, len(said), room)]


def weighted_loss(logits, ids, token_weights):
    """The mean next-token loss, each predicted token counting its own weight.

    Intention: token t is predicted from the tokens before it, so the weight
    of the token being predicted is the one that counts. A piece whose
    predicted tokens all weigh 0 gives 0 with no gradient.
    """
    import torch
    import torch.nn.functional as functional
    weights = torch.as_tensor(token_weights, dtype=torch.float32, device=logits.device)[1:]
    per_token = functional.cross_entropy(logits[0, :-1, :].float(), ids[0, 1:], reduction="none")
    mass = weights.sum()
    if float(mass) <= 0.0:
        return per_token.sum() * 0.0
    return (per_token * weights).sum() / mass
