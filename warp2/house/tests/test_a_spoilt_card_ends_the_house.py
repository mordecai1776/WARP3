# WARP3/warp2/house/tests/test_a_spoilt_card_ends_the_house.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_spoilt_card_ends_the_house.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/server.py (SpoiltCard, _handler, serve).
#  Description:
#    A driver-level CUDA fault ("CUDA error: ...", AcceleratorError) spoils
#    the card for the whole house process, so the house ends after that
#    request and the next ask starts it anew. Torch's recoverable "CUDA out
#    of memory" does not end it.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    (From 2026-11-20 14:44 UTC every house load failed with "CUDA error: out
#    of memory" while the card had 6.8 of 8 GB free; ending the process mended
#    it. BUILD_LOG 2147.)
# ============================================================================
from __future__ import annotations

import json
import threading
import urllib.request

from warp2.house import server


class AcceleratorError(RuntimeError):
    """Intention: named as torch names its driver-level fault."""


class _House:
    """Fails every chat with the fault it is given."""

    def __init__(self, fault):
        self.fault = fault

    def chat(self, name, prompt, tokens):
        raise self.fault

    def ps(self):
        return {"models": []}

    def give_back(self):
        pass

    def put_down(self, name=""):
        return {}


class _Stop:
    def raised(self):
        return False


class _Board:
    def register(self, name): pass

    def unregister(self): pass


class _Unfenced:
    def again(self): pass


def test_a_driver_fault_spoils_the_card_and_a_plain_oom_does_not():
    """Intention: AcceleratorError and "CUDA error:" spoil; torch's allocator OOM does not."""
    plain = server.SpoiltCard()
    assert plain.look(RuntimeError("CUDA out of memory. Tried to allocate 20 MiB")) is False
    assert plain.seen == ""
    named = server.SpoiltCard()
    assert named.look(AcceleratorError("CUDA error: out of memory\nSearch for ...")) is True
    assert named.seen == "AcceleratorError: CUDA error: out of memory"
    said = server.SpoiltCard()
    assert said.look(RuntimeError("CUDA error: an illegal memory access was encountered")) is True


def _serve_one(tmp_path, fault):
    """Intention: a house that fails one chat with `fault`; whether it has ended a few seconds after."""
    root = tmp_path / "root"
    (root / "warp2" / "house").mkdir(parents=True)
    state = tmp_path / "state"
    (state / "house").mkdir(parents=True)
    run = threading.Thread(target=server.serve, daemon=True,
                           kwargs=dict(root=root, state=state, house=_House(fault), stop=_Stop(), board=_Board(),
                                       fenced=_Unfenced(), residency=None))
    run.start()
    address = server.address_file(state)
    for _ in range(200):
        if address.exists():
            break
        run.join(0.02)
    port = json.loads(address.read_text())["port"]
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/chat", data=json.dumps(
        {"model": "m", "prompt": "x"}).encode(), headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(request).read()
    except urllib.error.HTTPError as exc:
        assert exc.code == 500
    run.join(5.0)
    return not run.is_alive()


def test_the_house_ends_after_a_spoilt_card(tmp_path):
    """Intention: one request failing with a driver fault -> the house's serve loop ends."""
    assert _serve_one(tmp_path, AcceleratorError("CUDA error: out of memory")) is True


def test_the_house_goes_on_after_a_plain_failure(tmp_path):
    """Intention: a load that fails for another reason leaves the house serving."""
    assert _serve_one(tmp_path, RuntimeError("could not load granite")) is False
