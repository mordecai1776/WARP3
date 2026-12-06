# WARP3/warp2/house/tests/test_a_failed_answer_keeps_only_measured_counts.py
#  Pathway   : WARP3/warp2/house/tests/test_a_failed_answer_keeps_only_measured_counts.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{text_runner,house,server}.py.
#  Description: failed generation keeps measured input counts and no invented output count.
# User intention: report the cause of failed model work without stale or unmeasured numbers.
import pytest
import torch

from warp2.house.house import House
from warp2.house.server import _handler, took_from
from warp2.house.text_runner import TextRunner


class _Tokenizer:
    """Intention: three measured input tokens, or a failure before any measurement."""
    chat_template = None
    pad_token_id = 0
    eos_token_id = 9

    def __init__(self, fails=False):
        """Intention: choose whether input measurement can finish."""
        self.fails = fails

    def __call__(self, text, return_tensors=None):
        """Intention: a failed tokenizer must not leave the preceding answer's counts."""
        if self.fails:
            raise ValueError("tokenizer could not read this input")
        return {"input_ids": torch.tensor([[1, 2, 3]])}


class _Model(torch.nn.Module):
    """Intention: fail after input measurement without allocating GPU memory."""
    def __init__(self):
        """Intention: a CPU parameter gives the real runner a device."""
        super().__init__()
        self.weight = torch.nn.Parameter(torch.zeros(1))

    def generate(self, **kwargs):
        """Intention: preserve the exact generation error through House.chat."""
        raise torch.OutOfMemoryError("simulated generation allocation failure")


class _Shelf:
    """Intention: a known text model, with an explicit requested output length."""
    def find(self, name):
        """Intention: no model loading is needed in this regression."""
        return {"kind": "text"}


class _Keeper:
    """Intention: provide one held runner to the actual House.chat path."""
    def __init__(self, runner):
        """Intention: retain the test's runner."""
        self.runner = runner

    def get(self, name):
        """Intention: reuse the model rather than loading anything."""
        return self.runner


def _house(tmp_path, tokenizer_fails=False):
    """Intention: seed stale counts so early failures cannot accidentally reuse them."""
    runner = TextRunner.__new__(TextRunner)
    runner.tokenizer, runner.model = _Tokenizer(tokenizer_fails), _Model()
    runner.adapter, runner.where = None, "cpu"
    runner.counted = {"prompt_tokens": 99, "made_tokens": 88, "asked_tokens": 77}
    return House(tmp_path, tmp_path, shelf=_Shelf(), keeper=_Keeper(runner)), runner


@pytest.mark.parametrize("wait", [0.0, 100.0])
def test_generation_failure_retains_input_counts_and_propagates(tmp_path, wait):
    """Intention: both timed and untimed requests preserve measurements before the failed generation."""
    house, runner = _house(tmp_path)
    with pytest.raises(torch.OutOfMemoryError, match="simulated generation"):
        house.chat("model", "input", tokens=8, wait=wait)
    # BUILD_LOG 2694: a failed answer also keeps what its hold measured (`weights`); the token counts stay as measured.
    assert {k: v for k, v in runner.counted.items() if k != "weights"} == {
        "prompt_tokens": 3, "made_tokens": None, "asked_tokens": 8}
    assert house.last["answer"] == runner.counted
    line = took_from(10.0, house.last)
    assert line["answer"]["made_tokens"] is None
    assert "seconds_per_token" not in line["answer"]


def test_tokenizer_failure_does_not_report_a_previous_answer(tmp_path):
    """Intention: before tokenization succeeds there are no measured counts for this request."""
    house, runner = _house(tmp_path, tokenizer_fails=True)
    with pytest.raises(ValueError, match="tokenizer could not"):
        house.chat("model", "input", tokens=8)
    assert runner.counted == {}
    assert "answer" not in house.last


def test_http_failure_has_the_counts_available_to_its_residency_line(tmp_path):
    """Intention: the actual handler still sends 500 while took_from can retain measured input counts."""
    house, runner = _house(tmp_path)
    handler = object.__new__(_handler(house, fenced=None))
    handler.path = "/api/chat"
    sent = []
    handler._send = lambda code, body: sent.append((code, body))
    handler._answer({"model": "model", "prompt": "input", "options": {"num_predict": 8}})
    assert sent[0][0] == 500
    assert "simulated generation" in sent[0][1]["error"]
    assert {k: v for k, v in took_from(10.0, house.last)["answer"].items() if k != "weights"} == {
        "prompt_tokens": 3, "made_tokens": None, "asked_tokens": 8}
