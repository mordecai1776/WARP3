# WARP3/warp2/house/tests/test_a_failed_answer_keeps_its_ram_low.py
#  Pathway   : WARP3/warp2/house/tests/test_a_failed_answer_keeps_its_ram_low.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{text_runner,house}.py, warp2/house/held_small/{book_linear,hold_tally}.py.
#  Description: BUILD_LOG 2694 - an answer that fails part-way still says what it held and the least free RAM it
#   saw (`weights.ram.lowest_mb`) on the house's line; before, only a finished answer wrote `weights`.
# User intention (Andrew, 2026-10-16): get everything in working order. Grok 1003 via Muse 3188: what record keeps
#   the free-RAM floor hit when an answer dies before its line is written?
from contextlib import contextmanager

import pytest
import torch

import warp2.house.held_small.book_linear as book_linear
from warp2.house.held_small.hold_tally import HoldTally
from warp2.house.house import House
from warp2.house.text_runner import TextRunner

MB = 1024 * 1024


class _Hold:
    """Intention: a stand-in answer hold that keeps a real HoldTally."""
    def __init__(self):
        """Intention: nothing brought from the last answer."""
        self.tally, self.brought = HoldTally(), 0


class _Tokenizer:
    """Intention: three input tokens."""
    chat_template = None
    pad_token_id = 0
    eos_token_id = 9

    def __call__(self, text, return_tensors=None):
        """Intention: the prompt's ids."""
        return {"input_ids": torch.tensor([[1, 2, 3]])}


class _Model(torch.nn.Module):
    """Intention: sees free RAM fall to 1,600 MB through the hold, then fails as a real answer can."""
    def __init__(self):
        """Intention: a CPU parameter gives the runner a device."""
        super().__init__()
        self.weight = torch.nn.Parameter(torch.zeros(1))
        self.hold = None

    def generate(self, **kwargs):
        """Intention: two spare looks, then the failure."""
        self.hold.tally.ram(6000 * MB, 3000 * MB)
        self.hold.tally.ram(1600 * MB, 3000 * MB)
        raise torch.OutOfMemoryError("simulated failure part-way")


class _Shelf:
    """Intention: a known text model."""
    def find(self, name):
        """Intention: no loading."""
        return {"kind": "text"}


class _Keeper:
    """Intention: the one held runner."""
    def __init__(self, runner):
        """Intention: keep it."""
        self.runner = runner

    def get(self, name):
        """Intention: reuse it."""
        return self.runner


def test_a_failed_answer_keeps_its_least_free_ram(tmp_path, monkeypatch):
    """Intention: the failed answer's counts carry weights.ram with the low it reached; the error still goes on."""
    model = _Model()

    @contextmanager
    def held(m, **kwargs):
        """Intention: hand the model the hold it fails inside."""
        model.hold = _Hold()
        yield model.hold

    monkeypatch.setattr(book_linear, "held_for_an_answer", held)
    runner = TextRunner.__new__(TextRunner)
    runner.tokenizer, runner.model, runner.adapter, runner.where = _Tokenizer(), model, None, "cpu"
    runner._carried = lambda: None
    house = House(tmp_path, tmp_path, shelf=_Shelf(), keeper=_Keeper(runner))
    with pytest.raises(torch.OutOfMemoryError, match="part-way"):
        house.chat("model", "input", tokens=8)
    ram = house.last["answer"]["weights"]["ram"]
    assert {key: ram[key] for key in ("start_mb", "floor_mb", "lowest_mb")} == {
        "start_mb": 6000.0, "floor_mb": 3000.0, "lowest_mb": 1600.0}
    assert ram["physical_free_fall_mb"] == 4400.0
    assert ram["copies_mb"] == ram["copies_most_mb"] == 0.0
    assert "others_mb" not in ram
    assert house.last["answer"]["made_tokens"] is None
