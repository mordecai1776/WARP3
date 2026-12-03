# WARP3/warp2/house/tests/test_the_residency_line_names_the_loader_path.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_the_residency_line_names_the_loader_path.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{server,residency}.py, warp2/house/held_small/text_base.py.
#  Description:
#    The house's residency line for an ask carries the asked model's own
#    load record (`run_small`: layers run small, streamed from the book, and
#    `floating_buffer`), so a later timing names the real loader path
#    straight off. A model the house does not hold leaves no such field.
#    text_base.loaded_by says True for a disk-placed model (FloatingLayerBuffer)
#    and False for one filled in place. (Fails on the old code: the line kept
#    only name/size/idle of what was held, and no loader path was named.)
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    (Codex 625, carried by Muse 2470: "Can the next loaded residency record
#    carry its run_small counts and whether FloatingLayerBuffer was attached,
#    beside request_id". BUILD_LOG 2275.)
# ============================================================================
from __future__ import annotations

import json
import threading
import urllib.request

from warp2.house import server
from warp2.house.residency import Residency

USED = {"layers_run_small": 0, "layers_streamed_from_book": 280, "rows": 0, "distinct_rows": 0,
        "floating_buffer": False}


class _Asks:
    """A stop raised after `n` POSTs have been answered."""

    def __init__(self, n):
        self.n, self.done = n, 0

    def raised(self):
        return self.done >= self.n


class _House:
    """Intention: a house holding model "g" (with its load record); "other" is not held."""

    def __init__(self, stop):
        self.stop = stop

    def chat(self, name, prompt, tokens, wait=0.0):
        self.stop.done += 1
        return {"model": name, "content": "ok", "where": "cuda", "cut": False}

    def ps(self):
        return {"models": [{"name": "g", "size": 1, "idle_seconds": 0, "run_small": dict(USED)}]}

    def give_back(self):
        return []

    def put_down(self, name=""):
        return {"put_down": []}


class _Board:
    def register(self, name): pass
    def unregister(self): pass


class _Unfenced:
    def again(self): pass


def _post(port, body):
    """Intention: one chat ask; its JSON answer."""
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(request, timeout=10).read())


def test_the_line_carries_the_asked_models_load_record(tmp_path):
    """Intention: an ask to a held model -> its line has run_small with floating_buffer; another model's has none."""
    stop = _Asks(2)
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
    _post(port, {"model": "g", "prompt": "hi"})
    _post(port, {"model": "other", "prompt": "hi"})
    serving.join(timeout=30)
    lines = [json.loads(x) for x in kept.file_for(1795046400.0).read_text().splitlines()]
    assert lines[0].get("run_small") == USED
    assert "run_small" not in lines[1]
    print("\n  [OK] the residency line names the asked model's loader path")


def test_loaded_by_names_the_floating_buffer():
    """Intention: a disk-placed model is said as streamed by FloatingLayerBuffer; one filled in place is not."""
    from warp2.house.held_small.text_base import loaded_by
    assert loaded_by({"a": 0, "b": "disk"}) == {"floating_buffer": True}
    assert loaded_by({"a": 0, "b": "cpu"}, {"layers_run_small": 3}) == {"layers_run_small": 3,
                                                                          "floating_buffer": False}
    assert loaded_by({"": "cpu"}, None) == {"floating_buffer": False}
    print("\n  [OK] loaded_by says which loader ran")
