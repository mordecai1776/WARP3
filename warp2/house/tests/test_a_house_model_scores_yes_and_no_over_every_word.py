# WARP3/warp2/house/tests/test_a_house_model_scores_yes_and_no_over_every_word.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_model_scores_yes_and_no_over_every_word.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/house/text_runner.py (TextRunner.chance, yes_no_ids,
#              only_marks); torch.
#  Description:
#    After BUILD_LOG 1706 the house's judges still could not be read: at
#    17:40 UTC (state/control/commands/done/hc_1710.json) qwen2.5-coder,
#    asked inside "[[verdict ", wanted digits and its end-of-turn, "yes"
#    and "no" were not among its likeliest twenty tokens, and the chance
#    came back None. The fixed options are now scored directly over every
#    token the model knows, so the chance is always a number; digits stop
#    the stepping, only marks (quotes, spaces, brackets) are stepped over.
#  User intention (Andrew, 2026-10-16, item f): "score the fixed options
#    directly; keep the text path only where logprobs are not available".
#    (BUILD_LOG 1707.)
# ============================================================================
from __future__ import annotations

import pytest

from warp2.house.text_runner import TextRunner

WORDS = ["[", "yes", "no", "verdict", " ", '"', "<|im_end|>"] + [str(d) for d in range(10)] + \
    [f"w{k}" for k in range(10)]


class _Tokenizer:
    """Intention: a small vocabulary where many digits and words come before yes and no; no chat form."""

    chat_template = None

    def __call__(self, text, return_tensors=None):
        """Intention: three tokens in."""
        import torch
        return {"input_ids": torch.tensor([[0, 3, 4]]), "attention_mask": torch.ones(1, 3, dtype=torch.long)}

    def decode(self, ids, skip_special_tokens=False):
        """Intention: the words of the ids."""
        return "".join(WORDS[int(i)] for i in ids)

    def get_vocab(self):
        """Intention: the spelling of each id, as a real tokenizer gives it ("Ġ" before a word that follows a space)."""
        return {("Ġ" + w if w in ("yes", "no") else w): i for i, w in enumerate(WORDS)}


class _Model:
    """Intention: a model that wants the digit 4 most, other digits and words next, and yes over no far down."""

    def parameters(self):
        """Intention: one parameter, on the processor."""
        import torch
        return iter([torch.zeros(1)])

    def modules(self):
        """Intention (BUILD_LOG 2270): no layers read from the book - an answer's hold (held_for_an_answer) walks
        the model's modules, as it does a real model's."""
        return iter([])

    def __call__(self, input_ids=None, attention_mask=None):
        """Intention: the same logits at every position."""
        import torch

        class _Out:
            """Intention: the logits only."""
        row = torch.full((len(WORDS),), -2.0)
        row[7:17] = -1.0
        row[11] = 0.0
        row[1], row[2] = -8.0, -9.0
        out = _Out()
        out.logits = row.repeat(1, int(input_ids.shape[1]), 1)
        return out


def test_yes_and_no_far_below_the_likeliest_twenty_are_still_read():
    pytest.importorskip("torch")
    import math
    runner = TextRunner("model")
    runner.tokenizer, runner.model = _Tokenizer(), _Model()
    found = runner.chance("[[say \"right?\"] prompt]\n[[verdict ")
    expected = math.exp(-8.0) / (math.exp(-8.0) + math.exp(-9.0))
    assert found == pytest.approx(expected, abs=1e-4)
    assert runner.looked[0]["token"] == "4"


def test_only_marks_are_stepped_over():
    from warp2.house.text_runner import only_marks
    assert only_marks('"') and only_marks(" ") and only_marks("[") and only_marks(" '")
    assert not only_marks("4") and not only_marks("<|im_end|>") and not only_marks(" yes")
