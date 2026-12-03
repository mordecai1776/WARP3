# WARP3/warp2/house/tests/test_a_house_chance_says_its_tokens.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_chance_says_its_tokens.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{house,text_runner}.py; torch (the runner test
#              only; skipped where torch is not installed).
#  Description:
#    A house yes/no chance's line says its shape as an answer's does: the
#    prompt's tokens, the mark tokens stepped over, the most it may step.
#    (Fails on the old code, which kept counts for answers only: granite-
#    4.1-3b's first chance after BUILD_LOG 2349, 2026-11-28 02:52Z, 81 s
#    working, could not say how long its prompt was.)
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    BUILD_LOG 2352.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.house.house import House
from warp2.house.text_runner import CHANCE_STEPS, TextRunner, answer_counts


class _Runner:
    """Intention: a held model that reads a chance and keeps its counts as the text runner does."""

    where = "card"

    def __init__(self):
        self.counted = {}
        self.looked = []

    def chance(self, prompt):
        self.counted = answer_counts(30, 1, CHANCE_STEPS + 1)
        return 0.7


class _NoChance:
    """Intention: a held model with no chance reader, still holding counts from an earlier answer."""

    where = "card"

    def __init__(self):
        self.counted = answer_counts(9, 9, 9)


class _Shelf:
    def find(self, name):
        return {"kind": "text", "path": "x", "adapter": None}


class _Keeper:
    def __init__(self, runner):
        self.runner = runner

    def get(self, name):
        return self.runner


def test_a_chance_puts_the_counts_on_last(tmp_path):
    house = House(tmp_path, tmp_path, shelf=_Shelf(), keeper=_Keeper(_Runner()))
    said = house.chance("m", "is it? [[verdict ")
    assert said["chance"] == 0.7
    assert house.last["answer"] == {"prompt_tokens": 30, "made_tokens": 1, "asked_tokens": CHANCE_STEPS + 1}


def test_no_reader_puts_no_old_counts_on(tmp_path):
    house = House(tmp_path, tmp_path, shelf=_Shelf(), keeper=_Keeper(_NoChance()))
    house.chance("m", "is it?")
    assert "answer" not in (house.last or {})


def test_the_text_runner_counts_its_chance():
    torch = pytest.importorskip("torch")
    words = ["yes", "no", " ", "x"]

    class _Tok:
        chat_template = None
        eos_token_id = None

        def __call__(self, text, return_tensors=None, add_special_tokens=True):
            ids = torch.tensor([[3] * 7])
            return {"input_ids": ids, "attention_mask": torch.ones_like(ids)}

        def decode(self, ids, skip_special_tokens=False):
            return "".join(words[int(i)] for i in ids)

    class _Out:
        def __init__(self, logits):
            self.logits = logits

    class _Model(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.w = torch.nn.Parameter(torch.zeros(1))
            self.seen = []

        def forward(self, input_ids=None, attention_mask=None):
            self.seen.append(int(input_ids.shape[1]))
            row = torch.tensor([0.0, -1.0, 5.0, -2.0]) if len(self.seen) == 1 else torch.tensor([2.0, 0.0, -5.0, -2.0])
            return _Out(row.expand(1, int(input_ids.shape[1]), 4).clone())

    runner = TextRunner.__new__(TextRunner)
    runner.tokenizer, runner.model, runner.counted = _Tok(), _Model(), {}
    found = runner.chance("is it?")
    assert found is not None and found > 0.5
    assert runner.counted == {"prompt_tokens": 7, "made_tokens": 1, "asked_tokens": CHANCE_STEPS + 1,
                              "made_are": "added marks",   # BUILD_LOG 2355
                              "weights": {"reads": 0, "read_mb": 0.0, "held": 0, "held_mb": 0.0,
                                          "reused": 0}}   # BUILD_LOG 2424: a model with no book layers read none
