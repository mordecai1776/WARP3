# WARP2/warp2/train/validation.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/validation.py
#  Used by   : warp2/train/finetune.py (LoRATrainer.train_epoch: the round is
#              read on rows it is not taught, and the best adapter kept).
#  Uses      : warp2/train/answer_loss.py (pieces, weighted_loss - the same
#              pieces and loss an example is taught with),
#              projects/behemoth_eye/eye/save_pace.py (save_share: the share
#              of a round's time that checking may take); stdlib hashlib, math.
#  Description:
#    A ROUND READ ON ROWS IT IS NOT TAUGHT. Measured 2026-11-09 on the record:
#    every round ran 3 passes over 2,501 rows, its training loss fell to
#    0.05-0.6, and the held-out jobs got no better or got worse - the model
#    learned its rows and nothing carried over. So:
#      - a slice of the rows is held back from teaching - the square root of
#        how many there are, chosen by a hash of each row's own words, so the
#        same row is always on the same side;
#      - the loss on that slice is read as the round goes (how often follows
#        the save share: checking takes about that share of the round), and at
#        the end of every pass;
#      - the adapter is kept each time that loss is the lowest so far; the
#        first time it rises above the lowest, the round ends there and the
#        kept adapter is the round's.
#    A round with too few rows to hold any back is taught as before.
#  User intention (Andrew, 2026-11-09 21:46): "Yeah, let's get all that in
#    there." (the plan: stop the overfitting; BUILD_LOG 1488.)
# ============================================================================
"""Rows held back from a round, the loss on them, and when that loss says to stop."""
from __future__ import annotations

import hashlib
import math


def held_back(samples: list) -> tuple:
    """(rows taught, rows held back): the square root of the count held back, chosen by each row's own hash.

    Intention: with fewer than four rows nothing is held back - there is no slice to speak of.
    """
    count = len(samples)
    hold = int(math.sqrt(count)) if count >= 4 else 0
    if not hold:
        return list(samples), []
    def mark(sample) -> str:
        """Intention: a row's place, from its own words."""
        return hashlib.sha256((str(sample.get("instruction", "")) + "\x00"
                               + str(sample.get("response", ""))).encode("utf-8")).hexdigest()
    ranked = sorted(range(count), key=lambda i: (mark(samples[i]), i))
    out = set(ranked[:hold])
    return [s for i, s in enumerate(samples) if i not in out], [samples[i] for i in sorted(out)]


def check_every(held: int) -> int:
    """Intention: how many taught rows between checks, so checking takes about the save share of the round."""
    from projects.behemoth_eye.eye.save_pace import save_share
    share = save_share()
    return max(1, int(held * (1.0 - share) / share))


def loss_on(model, tokenize, rows: list, length: int, device, amp_dtype, use_cuda: bool, parts_of) -> float | None:
    """The mean loss on the held-back rows, nothing learned; None when none could be read.

    Intention: read exactly as a row is taught (the same pieces, the same loss), so the two losses can be set side by
    side. `parts_of` turns a row into its (prompt, answer) as the trainer does.
    """
    import torch
    from warp2.train.answer_loss import pieces, weighted_loss
    was_training = model.training
    model.eval()
    total, counted = 0.0, 0
    try:
        with torch.no_grad():
            for row in rows:
                prompt, answer = parts_of(row)
                parts = pieces(tokenize, prompt, answer, length)
                if not parts:
                    continue
                plain = 0.0
                for ids, token_weights in parts:
                    tensor = torch.as_tensor([ids], dtype=torch.long, device=device)
                    with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_cuda):
                        logits = model(input_ids=tensor).logits
                    plain += float(weighted_loss(logits, tensor, token_weights))
                total += plain / len(parts)
                counted += 1
    finally:
        if was_training:
            model.train()
    return total / counted if counted else None


class BestSoFar:
    """The lowest held-back loss seen, and whether the round should end."""

    def __init__(self) -> None:
        """Intention: nothing read yet."""
        self.best = None
        self.readings: list = []

    def read(self, loss) -> str:
        """Intention: "keep" when this is the lowest so far, "stop" the first time it is above the lowest, "" when
        nothing could be read."""
        if loss is None:
            return ""
        self.readings.append(round(float(loss), 4))
        if self.best is None or float(loss) < self.best:
            self.best = float(loss)
            return "keep"
        return "stop" if float(loss) > self.best else ""
