# WARP3/warp2/house/tests/test_a_house_line_says_load_and_work_time.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_line_says_load_and_work_time.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{server,residency,house}.py.
#  Description:
#    Each house residency line says how long its ask took ("took": seconds),
#    and - when the house says how its model was had - whether the model had
#    to be loaded, how long the load took and how long the answer itself
#    took. A model already held is not loaded again and says so. (Fails on
#    the old code, which kept no time on the line: house answers took
#    390-2,331 s on 2026-11-26 and nothing said where the time went.)
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    BUILD_LOG 2268.
# ============================================================================
from __future__ import annotations

import json
import threading
import urllib.request

from warp2.house import server
from warp2.house.house import House
from warp2.house.residency import Residency


class _Asks:
    """A stop raised after `n` POSTs have been answered."""

    def __init__(self, n):
        self.n, self.done = n, 0

    def raised(self):
        return self.done >= self.n


class _House:
    """Intention: a house that says its model was loaded, taking 0.2 s to load, then answers."""

    def __init__(self, stop):
        self.stop, self.last = stop, {}

    def chat(self, name, prompt, tokens, wait=0.0):
        self.last = {"loaded": True, "load_seconds": 0.2}
        threading.Event().wait(0.3)
        self.stop.done += 1
        return {"model": name, "content": "ok", "where": "cpu"}

    def ps(self):
        return {"models": []}

    def give_back(self):
        return []

    def put_down(self, name=""):
        return {"put_down": []}


class _Board:
    def register(self, name): pass
    def unregister(self): pass


class _Unfenced:
    def again(self): pass


def test_the_line_splits_the_time_into_load_and_work(tmp_path):
    """Intention: one served ask -> its line has took.seconds >= 0.3, loaded True, load 0.2, work the rest."""
    stop = _Asks(1)
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: 1795046400.0)
    serving = threading.Thread(target=server.serve, args=(tmp_path, tmp_path, _House(stop), stop, _Board(),
                                                          _Unfenced(), kept), daemon=True)
    serving.start()
    address = server.address_file(tmp_path)
    for _ in range(200):
        if address.exists():
            break
        threading.Event().wait(0.05)
    port = json.loads(address.read_text())["port"]
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/chat",
                                     data=json.dumps({"model": "m", "prompt": "hi"}).encode(),
                                     headers={"Content-Type": "application/json"})
    urllib.request.urlopen(request, timeout=10).read()
    serving.join(timeout=30)
    line = json.loads(kept.file_for(1795046400.0).read_text().splitlines()[0])
    took = line["took"]
    assert took["seconds"] >= 0.3 and took["loaded"] is True and took["load_seconds"] == 0.2
    assert abs(took["work_seconds"] - (took["seconds"] - 0.2)) <= 0.11
    print("\n  [OK] the house's line says the ask's time, and its split into loading and working")


def test_took_from_without_the_houses_word_keeps_only_seconds():
    """Intention: a house that says nothing of its load -> only the whole time, no made-up split."""
    assert server.took_from(1.234, None) == {"seconds": 1.2}
    assert server.took_from(5.0, {}) == {"seconds": 5.0}


class _Shelf:
    def find(self, name):
        return {"kind": "text", "path": "p", "adapter": None}


class _Keeper:
    """Intention: a keeper already holding the model."""

    def get(self, name):
        return object()


def test_a_held_model_says_it_was_not_loaded(tmp_path):
    """Intention: House.runner on a held model -> last says loaded False with its (small) seconds."""
    made = House(tmp_path, tmp_path, shelf=_Shelf(), keeper=_Keeper())
    made.runner("m")
    assert made.last["loaded"] is False and made.last["load_seconds"] >= 0.0
