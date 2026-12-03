# WARP3/warp2/house/tests/test_a_house_ask_waits_its_learned_patience.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_ask_waits_its_learned_patience.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/models/roster.py (_house), warp2/house/client.py,
#              warp2/models/patience.py.
#  Description:
#    BUILD_LOG 2177. On 2026-11-22 the runner waited over two hours inside
#    wire_the_kg on one house answer that never came: the house ask had no
#    clock, while every other model is watched by its learned patience. These
#    show the house ask now waits that patience, that a timed-out ask ends as
#    Unreachable and doubles the room, and that an answer keeps it.
#  User intention (Andrew, 2026-09-24): "there should not be a time out, just
#    a check to make sure it is still running - and if there really has to be
#    one make it adaptive, so if everything fails then it tries again with
#    more and more time until something does not fail."
# ============================================================================
from __future__ import annotations

import io
import json

import pytest


def _client_with(tmp_path, monkeypatch, opener):
    """Intention: a house client that finds the house at once and asks through the test's own opener."""
    from warp2.house import client as client_module
    monkeypatch.setattr(client_module.HouseClient, "_base", lambda self: "http://127.0.0.1:1")
    monkeypatch.setattr(client_module, "give_card_back", lambda: None)
    real_init = client_module.HouseClient.__init__

    def init(self, root, state, opener_=None, wait=0.0):
        """Intention: the real client, but with the test's opener."""
        real_init(self, root, state, opener, wait)
    monkeypatch.setattr(client_module.HouseClient, "__init__", init)


def test_a_house_ask_is_given_its_models_call_budget(tmp_path, monkeypatch):
    """Intention: the opener is told how long it may wait - the model's learned call budget."""
    from warp2.models import roster
    from warp2.models.patience import Patience
    seen = []

    def opener(request, timeout=None):
        """Intention: notes the wait and answers."""
        seen.append(timeout)
        return io.BytesIO(json.dumps({"message": {"content": "yes"}}).encode("utf-8"))
    _client_with(tmp_path, monkeypatch, opener)
    patience = Patience(tmp_path / "patience.json")
    said = roster._house(tmp_path, tmp_path / "state", "coder", {"name": "coder", "how": "house"}, patience)("q")
    assert said == "yes"
    assert seen == [patience.call_budget("coder")] and seen[0] > 0
    assert json.loads((tmp_path / "patience.json").read_text())["coder"]["answered"] == 1


def test_a_house_ask_with_no_answer_in_time_ends_and_doubles_its_room(tmp_path, monkeypatch):
    """Intention: no answer in time is Unreachable (the asker moves on) and the next allowance grows."""
    from warp2.models import roster
    from warp2.models.backends import Unreachable
    from warp2.models.patience import Patience

    def opener(request, timeout=None):
        """Intention: the house that never answers."""
        raise TimeoutError("timed out")
    _client_with(tmp_path, monkeypatch, opener)
    patience = Patience(tmp_path / "patience.json")
    before = patience.whole("coder")
    with pytest.raises(Unreachable):
        roster._house(tmp_path, tmp_path / "state", "coder", {"name": "coder", "how": "house"}, patience)("q")
    row = json.loads((tmp_path / "patience.json").read_text())["coder"]
    assert row["whole"] == before * 2 and row["missed"] == 1


def test_a_client_with_no_wait_keeps_no_clock(tmp_path, monkeypatch):
    """Intention: other askers (pictures, guesses) that set no wait are asked as before - no timeout given."""
    from warp2.house.client import HouseClient
    seen = []

    def opener(request, **kw):
        """Intention: notes what it was given."""
        seen.append(kw)
        return io.BytesIO(json.dumps({"message": {"content": "ok"}}).encode("utf-8"))
    _client_with(tmp_path, monkeypatch, opener)
    assert HouseClient(tmp_path, tmp_path / "state").chat("m", "p") == "ok"
    assert seen == [{}]
