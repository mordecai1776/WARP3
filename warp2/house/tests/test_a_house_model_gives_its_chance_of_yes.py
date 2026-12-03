# WARP3/warp2/house/tests/test_a_house_model_gives_its_chance_of_yes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_model_gives_its_chance_of_yes.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/house/text_runner.py (open_tag,
#              TextRunner.chance), warp2/house/house.py (House.chance),
#              warp2/house/server.py (/api/chance, code_mark, serve),
#              warp2/house/client.py (HouseClient.chance),
#              warp2/models/roster.py (_house_chance); torch (one test).
#  Description:
#    The house's language models were never read by their chance of "yes":
#    a judge's words came back and the tag door blanked them (not tags), so
#    no model judge could be read (state/training/outputs.jsonl, 11-10 to
#    11-17). The house holds each model itself, so its next-token chances
#    are there. Now:
#      - a question ending inside an open tag ("[[verdict ") is answered
#        from inside that tag, so the first word is the verdict;
#      - every "yes" and "no" word among the likeliest next tokens counts,
#        read where the first word comes (a quote or space before it is
#        stepped over - measured 17:12 UTC with qwen2.5-coder);
#      - the house answers POST /api/chance; the client reads it, and a house
#        started before this build (404) gives None, so the text path stays;
#      - the roster enlists a house model with that chance;
#      - the house ends itself when its own code is written again, so the
#        next ask starts it on the new code.
#  User intention (Andrew, 2026-10-16, item f): "score the fixed options
#    directly; keep the text path only where logprobs are not available".
#    (BUILD_LOG 1706.)
# ============================================================================
from __future__ import annotations

import io
import json
import os
import threading
import time
import urllib.error
from http.server import HTTPServer

import pytest

from warp2.house.house import House
from warp2.house.text_runner import TextRunner, open_tag


def test_a_question_ending_inside_an_open_tag_is_answered_from_inside_it():
    assert open_tag("[[say \"is it right?\"] prompt]\n[[verdict ") == "[[verdict "
    assert open_tag("[[say \"is it right?\"] prompt]") == ""
    assert open_tag("") == ""


class _Tokenizer:
    """Intention: five tokens, no chat form; notes the text it was given."""

    chat_template = None
    words = ["[", "yes", "no", "verdict", " ", '"']

    def __init__(self) -> None:
        """Intention: nothing given yet."""
        self.given = []

    def __call__(self, text, return_tensors=None):
        """Intention: the text noted; three tokens in."""
        import torch
        self.given.append(text)
        return {"input_ids": torch.tensor([[0, 3, 4]]), "attention_mask": torch.ones(1, 3, dtype=torch.long)}

    def decode(self, ids, skip_special_tokens=False):
        """Intention: the words of the ids."""
        return "".join(self.words[int(i)] for i in ids)


class _Model:
    """Intention: a model that first writes a quote (no word), then most likely "yes", then "no"."""

    def parameters(self):
        """Intention: one parameter, on the processor."""
        import torch
        return iter([torch.zeros(1)])

    def modules(self):
        """Intention (BUILD_LOG 2270): no layers read from the book - an answer's hold (held_for_an_answer) walks
        the model's modules, as it does a real model's."""
        return iter([])

    def __call__(self, input_ids=None, attention_mask=None):
        """Intention: logits for each position; the last favours yes three to one over no."""
        import math
        import torch

        class _Out:
            """Intention: the logits only."""
        out = _Out()
        if int(input_ids.shape[1]) == 3:
            row = torch.tensor([-30.0, -30.0, -30.0, -30.0, -30.0, 0.0])
        else:
            row = torch.tensor([-9.0, math.log(3.0), 0.0, -9.0, -9.0, -9.0])
        out.logits = row.repeat(1, int(input_ids.shape[1]), 1)
        return out


def test_a_held_language_model_gives_its_chance_of_yes_from_its_token_chances():
    pytest.importorskip("torch")
    runner = TextRunner("model")
    runner.tokenizer, runner.model = _Tokenizer(), _Model()
    found = runner.chance("[[say \"right?\"] prompt]\n[[verdict ")
    assert found == pytest.approx(0.75, abs=1e-3)
    assert runner.tokenizer.given[-1].endswith("[[verdict ")
    assert runner.looked[0]["token"] == "yes"


class _Runner:
    """Intention: a held model that says its chance."""

    where = "test"

    def chance(self, prompt: str) -> float:
        """Intention: a fixed chance."""
        return 0.8


class _Shelf:
    """Intention: one text model on the shelf."""

    def find(self, name: str) -> dict:
        """Intention: the one entry."""
        return {"name": name, "kind": "text"}


class _Keeper:
    """Intention: the runner already held."""

    def get(self, name: str):
        """Intention: the held runner."""
        return _Runner()


class _Fence:
    """Intention: a fence that measures nothing."""

    def again(self) -> None:
        """Intention: nothing to measure."""


def test_the_house_answers_a_chance_at_its_door(tmp_path):
    from warp2.house.client import HouseClient
    from warp2.house.server import _handler
    house = House(tmp_path, tmp_path / "state", shelf=_Shelf(), keeper=_Keeper())
    assert house.chance("granite", "q") == {"model": "granite", "chance": 0.8, "where": "test", "looked": []}
    server = HTTPServer(("127.0.0.1", 0), _handler(house, _Fence()))
    threading.Thread(target=server.handle_request, daemon=True).start()
    try:
        client = HouseClient(tmp_path, tmp_path / "state")
        client._base = lambda: f"http://127.0.0.1:{server.server_address[1]}"
        assert client.chance("granite", "[[verdict ") == pytest.approx(0.8)
    finally:
        server.server_close()


def test_a_house_started_before_the_chance_door_leaves_the_text_path(tmp_path):
    from warp2.house.client import HouseClient, HouseUnreachable

    def opener(request):
        """Intention: the old house's answer - no such door."""
        raise urllib.error.HTTPError(request.full_url, 404, "no", {}, io.BytesIO(b'{"error": "no /api/chance"}'))
    client = HouseClient(tmp_path, tmp_path / "state", opener=opener)
    client._base = lambda: "http://127.0.0.1:1"
    assert client.chance("granite", "q") is None

    def broken(request):
        """Intention: a house that failed for another reason."""
        raise urllib.error.HTTPError(request.full_url, 500, "no", {}, io.BytesIO(b'{"error": "out of room"}'))
    client.opener = broken
    with pytest.raises(HouseUnreachable):
        client.chance("granite", "q")


def test_the_roster_enlists_a_house_model_with_its_chance(tmp_path, monkeypatch):
    from warp2.house import client as client_module
    from warp2.models import roster
    from warp2.models.backends import Unreachable
    monkeypatch.setattr(client_module.HouseClient, "chance", lambda self, model, prompt: 0.6)
    assert roster._house_chance(tmp_path, tmp_path / "state", "granite")("q") == 0.6

    def gone(self, model, prompt):
        """Intention: a house that could not be reached."""
        raise client_module.HouseUnreachable("ended")
    monkeypatch.setattr(client_module.HouseClient, "chance", gone)
    with pytest.raises(Unreachable):
        roster._house_chance(tmp_path, tmp_path / "state", "granite")("q")


def test_the_house_ends_itself_when_its_code_is_written_again(tmp_path):
    from warp2.house import server as server_module
    code = tmp_path / "warp2" / "house" / "house.py"
    code.parent.mkdir(parents=True)
    code.write_text("# old\n", encoding="utf-8")
    os.utime(code, (time.time() - 100, time.time() - 100))

    class _Stop:
        """Intention: never raised."""

        def raised(self) -> bool:
            """Intention: no ALL_STOP."""
            return False

    class _Board:
        """Intention: a register that notes nothing."""

        def register(self, name) -> None:
            """Intention: nothing."""

        def unregister(self) -> None:
            """Intention: nothing."""

    class _Quiet:
        """Intention: a house holding nothing."""

        def give_back(self) -> list:
            """Intention: nothing to give back; the code is written again on the first beat."""
            code.write_text("# new\n", encoding="utf-8")
            return []

        def put_down(self, name: str = "") -> dict:
            """Intention: nothing held."""
            return {"put_down": []}

    ended = threading.Event()

    def run():
        """Intention: serve until the house ends itself."""
        server_module.serve(tmp_path, tmp_path / "state", house=_Quiet(), stop=_Stop(), board=_Board(),
                            fenced=_Fence())
        ended.set()
    threading.Thread(target=run, daemon=True).start()
    assert ended.wait(120), "the house kept serving on old code"
    assert json.loads((tmp_path / "state" / "house" / "address.json").read_text(encoding="utf-8"))["port"]
