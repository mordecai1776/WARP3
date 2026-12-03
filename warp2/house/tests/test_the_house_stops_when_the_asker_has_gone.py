# WARP3/warp2/house/tests/test_the_house_stops_when_the_asker_has_gone.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_the_house_stops_when_the_asker_has_gone.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/{client,server,house,text_runner}.py,
#              warp2/models/roster.py (_house), warp2/models/patience.py.
#  Description:
#    BUILD_LOG 2178. On 2026-11-22 the runner gave up on granite-4.1-3b at
#    its 600 s twice, and the house kept working 11-12 more minutes for no
#    one each time (residency 16:17 and 16:54 UTC: 1266 s and 1341 s,
#    asker_left), so the next ask waited behind it. These show the asker's
#    wait now goes with the ask, the house works no longer than it, a cut
#    answer ends the ask as running out (patience grows), and an ask with no
#    wait is answered as before.
#  User intention (Andrew, 2026-11-06): Clean - "nothing left behind".
#    Andrew, 2026-09-24: "if there really has to be one make it adaptive".
# ============================================================================
from __future__ import annotations

import io
import json

import pytest


def _client_with(monkeypatch, opener):
    """Intention: a house client that finds the house at once and asks through the test's own opener."""
    from warp2.house import client as client_module
    monkeypatch.setattr(client_module.HouseClient, "_base", lambda self: "http://127.0.0.1:1")
    monkeypatch.setattr(client_module, "give_card_back", lambda: None)
    real_init = client_module.HouseClient.__init__

    def init(self, root, state, opener_=None, wait=0.0):
        """Intention: the real client, but with the test's opener."""
        real_init(self, root, state, opener, wait)
    monkeypatch.setattr(client_module.HouseClient, "__init__", init)


def test_the_asker_s_wait_goes_with_the_ask(tmp_path, monkeypatch):
    """Intention: the body the house gets carries how long the asker waits."""
    from warp2.house.client import HouseClient
    bodies = []

    def opener(request, **kw):
        """Intention: notes the body and answers."""
        bodies.append(json.loads(request.data.decode("utf-8")))
        return io.BytesIO(json.dumps({"message": {"content": "ok"}}).encode("utf-8"))
    _client_with(monkeypatch, opener)
    assert HouseClient(tmp_path, tmp_path / "state", wait=600.0).chat("m", "p") == "ok"
    assert bodies[0]["wait"] == 600.0
    assert HouseClient(tmp_path, tmp_path / "state").chat("m", "p") == "ok"
    assert "wait" not in bodies[1]


def test_a_cut_answer_ends_the_ask_as_running_out(tmp_path, monkeypatch):
    """Intention: an answer the house cut at the wait is not whole: Unreachable, and the room doubles."""
    from warp2.models import roster
    from warp2.models.backends import Unreachable
    from warp2.models.patience import Patience

    def opener(request, **kw):
        """Intention: the house that had to stop at the asker's wait."""
        return io.BytesIO(json.dumps({"message": {"content": "half an"}, "cut": True}).encode("utf-8"))
    _client_with(monkeypatch, opener)
    patience = Patience(tmp_path / "patience.json")
    before = patience.whole("coder")
    with pytest.raises(Unreachable):
        roster._house(tmp_path, tmp_path / "state", "coder", {"name": "coder", "how": "house"}, patience)("q")
    row = json.loads((tmp_path / "patience.json").read_text())["coder"]
    assert row["whole"] == before * 2 and row["missed"] == 1


class _Runner:
    """A held model that notes what it was asked and may say it was cut."""

    where = "card"

    def __init__(self, cut=False):
        """Intention: what it will say about being cut."""
        self.asked, self._cut = [], cut

    def answer(self, prompt, tokens, **kw):
        """Intention: notes the ask; cut when told to be and given a clock."""
        self.asked.append(kw)
        self.cut = self._cut and "wait" in kw
        return "words"


def _house_with(runner):
    """Intention: a House with its shelf and runner stood in, nothing loaded."""
    from warp2.house.house import House
    house = object.__new__(House)
    house.shelf = type("Shelf", (), {"find": staticmethod(lambda name: {"max_tokens": 8})})()
    house.runner = lambda name: runner
    return house


def test_the_house_works_no_longer_than_the_asker_waits():
    """Intention: the wait reaches the runner, and its cut is said; no wait asks as before."""
    runner = _Runner(cut=True)
    got = _house_with(runner).chat("m", "p", 8, wait=30.0)
    assert got["cut"] is True and got["content"] == "words"
    assert 0 < runner.asked[0]["wait"] <= 30.0
    got = _house_with(runner).chat("m", "p", 8)
    assert runner.asked[1] == {} and not got.get("cut")


def test_the_server_passes_the_wait_and_says_cut():
    """Intention: the chat door hands the body's wait to the house and its cut to the asker."""
    from warp2.house.server import _handler
    seen = {}

    class House:
        """Stands in for the house."""

        def chat(self, model, prompt, tokens, wait=0.0):
            """Intention: notes the wait; cut."""
            seen["wait"] = wait
            return {"model": model, "content": "x", "where": "card", "cut": True}
    handler = object.__new__(_handler(House(), fenced=None))
    handler.path = "/api/chat"
    sent = []
    handler._send = lambda code, body: sent.append((code, body))
    handler._answer({"model": "m", "prompt": "p", "wait": 12.5})
    assert seen["wait"] == 12.5 and sent[0][0] == 200 and sent[0][1]["cut"] is True


def test_the_runner_stops_generating_at_the_wait(monkeypatch):
    """Intention: generate is given max_time = the wait, and a stop by the clock is said as cut."""
    import torch
    from warp2.house.text_runner import TextRunner
    given = {}
    # Intention: measure the exact expiry without relying on a real sleep returning at its requested time.
    clock = {"now": 0.0}
    monkeypatch.setattr("time.monotonic", lambda: clock["now"])

    class Tok:
        """Stands in for a tokenizer."""
        pad_token_id, eos_token_id, chat_template = 0, 9, None

        def __call__(self, text, return_tensors=None):
            """Intention: three tokens in."""
            return {"input_ids": torch.tensor([[1, 2, 3]]), "attention_mask": torch.ones(1, 3, dtype=torch.long)}

        def decode(self, ids, skip_special_tokens=True):
            """Intention: some words."""
            return "half"

        def apply_chat_template(self, *a, **k):
            """Intention: the prompt as it is."""
            return "p"

    class Model(torch.nn.Module):
        """Stands in for a model: its clock runs out after one token."""

        def __init__(self):
            """Intention: one parameter so a device is found."""
            super().__init__()
            self.w = torch.nn.Parameter(torch.zeros(1))

        def generate(self, **kw):
            """Intention: notes what it was given; one token made, not its end."""
            given.update(kw)
            clock["now"] += float(kw.get("max_time") or 0.0)
            return torch.tensor([[1, 2, 3, 4]])
    runner = object.__new__(TextRunner)
    runner.tokenizer, runner.model = Tok(), Model()
    runner.answer("p", 8, wait=0.05)
    assert given["max_time"] == 0.05 and runner.cut is True
    given.clear()
    runner.answer("p", 8)
    assert "max_time" not in given and runner.cut is False
