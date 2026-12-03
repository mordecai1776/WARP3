# WARP3/warp2/house/tests/test_an_asker_gives_the_card_back_before_asking.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_an_asker_gives_the_card_back_before_asking.py
#  Used by   : pytest, CHECK_FIXES.bat
#  Uses      : warp2.house.client
#  Description:
#    Proves the asker gives back the card memory torch caches but does not use
#    before it asks the house, and never loads torch only to do it
#    (BUILD_LOG 1850c).
#  User intention (Andrew, 2026-11-09 18:37): "if it has more, it needs to
#    adjust to that."
# ============================================================================
"""An asker gives the card back before it asks the house."""
import io
import json
import sys
import types

from warp2.house import client as house_client
from warp2.house.client import HouseClient


class _Answer(io.BytesIO):
    """Intention: an HTTP answer as urlopen gives it, usable in a with block."""

    def __enter__(self):
        """Intention: the answer itself."""
        return self

    def __exit__(self, *exc) -> bool:
        """Intention: nothing held."""
        return False


def _fake_torch(log: list, card: bool = True):
    """Intention: a torch whose card says when its cache is given back."""
    cuda = types.SimpleNamespace(is_available=lambda: card, empty_cache=lambda: log.append("given back"))
    return types.SimpleNamespace(cuda=cuda)


def _client(tmp_path, log: list) -> HouseClient:
    """Intention: a client whose house is always there and whose answer notes when it was asked."""
    def opener(request):
        log.append("asked")
        return _Answer(json.dumps({"message": {"content": "yes"}}).encode("utf-8"))
    made = HouseClient(tmp_path, tmp_path, opener=opener)
    made._base = lambda: "http://127.0.0.1:1"
    return made


def test_the_card_is_given_back_before_the_ask(tmp_path, monkeypatch):
    """Intention: with torch in use and a card, the cache goes back first, then the house is asked."""
    log: list = []
    monkeypatch.setitem(sys.modules, "torch", _fake_torch(log))
    assert _client(tmp_path, log).chat("m", "hello", 4) == "yes"
    assert log == ["given back", "asked"]


def test_torch_is_not_loaded_only_to_give_back(tmp_path, monkeypatch):
    """Intention: a process that never used torch asks without it being loaded."""
    log: list = []
    monkeypatch.delitem(sys.modules, "torch", raising=False)
    assert house_client.give_card_back() is False
    assert _client(tmp_path, log).chat("m", "hello", 4) == "yes"
    assert log == ["asked"] and "torch" not in sys.modules


def test_no_card_means_nothing_given(tmp_path, monkeypatch):
    """Intention: torch without a card gives nothing back and still asks."""
    log: list = []
    monkeypatch.setitem(sys.modules, "torch", _fake_torch(log, card=False))
    assert _client(tmp_path, log).chat("m", "hello", 4) == "yes"
    assert log == ["asked"]
