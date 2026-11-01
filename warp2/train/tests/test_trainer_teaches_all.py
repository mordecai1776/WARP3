# WARP2/warp2/train/tests/test_trainer_teaches_all.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_trainer_teaches_all.py
#  Used by   : pytest.
#  Uses      : warp2/train/teach_order.py, warp2/train/answer_loss.py,
#              warp2/train/teach_example.py, warp2/train/finetune.py; torch
#              (a tiny model, CPU only).
#  Description:
#    The trainer teaches every row, by weight, the answer most of all, and a
#    long answer whole in pieces rather than cut off.
#  User intention (Andrew): "the training should be everything that is known
#    ... each thing should have its own weighting" (checks A2, A9, 2026-10-09).
# ============================================================================
from __future__ import annotations

import inspect

import pytest

from warp2.train.answer_loss import chat_parts, pieces, weighted_loss
from warp2.train.teach_order import teach_order


def _chars(text):
    """Intention: a stand-in tokenizer — one id per character, small enough for a tiny model."""
    return [ord(c) % 50 for c in text]


def test_every_row_comes_once_each_epoch():
    order = teach_order([1.0] * 2594, seed="1")
    assert sorted(order) == list(range(2594))


def test_heavier_rows_tend_to_come_first_and_bad_weights_stay_in():
    weights = [8.0] * 50 + [0.05] * 50 + [None, "x", -1, float("nan")]
    order = teach_order(weights, seed="2")
    assert sorted(order) == list(range(len(weights)))
    first_half = order[:50]
    assert sum(1 for i in first_half if i < 50) > 40


def test_the_same_seed_gives_the_same_order():
    assert teach_order([1, 2, 3, 4], "e1") == teach_order([1, 2, 3, 4], "e1")


def test_a_short_example_is_one_piece_with_the_prompt_light():
    prompt, answer = chat_parts("ask", "say")
    parts = pieces(_chars, prompt, answer, 1024, share=0.1)
    assert len(parts) == 1
    ids, w = parts[0]
    assert len(ids) == len(prompt) + len(answer)
    assert w[:len(prompt)] == [0.1] * len(prompt)
    assert w[len(prompt):] == [1.0] * len(answer)


def test_a_long_answer_is_split_never_cut():
    prompt, answer = "p" * 40, "a" * 500
    parts = pieces(_chars, prompt, answer, 100, share=0.1)
    context = 100 // 4
    taught = sum(len(ids) - context for ids, _ in parts)
    assert taught == len(answer)
    assert all(len(ids) <= 100 for ids, _ in parts)
    assert all(w[:context] == [0.1] * context for _, w in parts)


def test_the_loss_counts_only_weighted_tokens():
    torch = pytest.importorskip("torch")
    logits = torch.zeros(1, 4, 5)
    logits[0, 0, 1] = 10.0   # predicts token 1 well, the light prompt token
    ids = torch.tensor([[0, 1, 2, 3]])
    everything = weighted_loss(logits, ids, [1, 1, 1, 1])
    answer_only = weighted_loss(logits, ids, [0, 0, 1, 1])
    assert float(answer_only) > float(everything)
    nothing = weighted_loss(logits, ids, [1, 0, 0, 0])
    assert float(nothing) == 0.0


def test_teaching_one_example_adds_a_gradient_and_reports_its_loss():
    torch = pytest.importorskip("torch")
    from warp2.train.teach_example import teach_example

    class Tiny(torch.nn.Module):
        """Intention: the smallest causal model with a `.logits` answer, like a real one."""

        def __init__(self):
            super().__init__()
            self.embed = torch.nn.Embedding(50, 8)
            self.head = torch.nn.Linear(8, 50)

        def forward(self, input_ids):
            class Out:
                pass
            out = Out()
            out.logits = self.head(self.embed(input_ids))
            return out

    model = Tiny()
    loss = teach_example(model, _chars, "p" * 20, "a" * 300, 2.0, 64,
                         torch.device("cpu"), torch.float32, False, 4)
    assert loss is not None and loss > 0
    assert model.head.weight.grad is not None
    assert float(model.head.weight.grad.abs().sum()) > 0


def test_the_trainer_takes_every_row_unless_a_cap_is_set():
    from warp2.train.finetune import LoRATrainer
    signature = inspect.signature(LoRATrainer.train_epoch)
    assert signature.parameters["max_steps"].default is None
    source = inspect.getsource(LoRATrainer.train_epoch)
    assert "teach_order" in source and "teach_example" in source
    assert "samples[:max_steps]" not in source
