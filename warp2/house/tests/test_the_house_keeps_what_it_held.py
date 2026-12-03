# WARP3/warp2/house/tests/test_the_house_keeps_what_it_held.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_the_house_keeps_what_it_held.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{server,residency}.py.
#  Description:
#    After every request it answers, the house writes one line to
#    state/house/residency/<day>.jsonl: what was asked, how it went, where
#    the model ran, every model then held with its size, and the house's own
#    size. A failed ask is kept too, and a line that cannot be written never
#    stops the house answering.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    (The 2026-11-18 17:57-18:55 UTC house growth had no record of what was
#    held or where. BUILD_LOG 1972.)
# ============================================================================
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

from warp2.house import server
from warp2.house.residency import Residency


class _Asks:
    """A stop raised after `n` POSTs have been answered."""

    def __init__(self, n):
        self.n, self.done = n, 0

    def raised(self):
        return self.done >= self.n


class _House:
    """A house holding one 2 GB model that answers on GPU, and fails for an unknown model."""

    def __init__(self, stop):
        self.stop = stop

    def chat(self, name, prompt, tokens):
        self.stop.done += 1
        if name != "known":
            raise RuntimeError("could not load")
        return {"model": name, "content": "hi", "where": "cuda:0 28/28 layers"}

    def ps(self):
        return {"models": [{"name": "known", "size": 2 * 2 ** 30, "idle_seconds": 0.0, "run_small": {}}]}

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
    """Intention: one chat ask; the status whether it went or failed."""
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    try:
        return urllib.request.urlopen(request, timeout=10).status
    except urllib.error.HTTPError as exc:
        return exc.code


def test_each_answered_request_leaves_a_line_of_what_was_held_and_where(tmp_path):
    """Intention: one good ask and one failed ask -> two lines, with model, status, where, held and the house's size."""
    stop = _Asks(2)
    kept = Residency(tmp_path, own=lambda: 3 * 2 ** 30, clock=lambda: 1795046400.0)
    serving = threading.Thread(target=server.serve, args=(tmp_path, tmp_path, _House(stop), stop, _Board(),
                                                          _Unfenced(), kept), daemon=True)
    serving.start()
    address = server.address_file(tmp_path)
    for _ in range(200):
        if address.exists():
            break
        threading.Event().wait(0.05)
    port = json.loads(address.read_text())["port"]
    assert _post(port, {"model": "known", "prompt": "hello"}) == 200
    assert _post(port, {"model": "unknown", "prompt": "hello"}) == 500
    serving.join(timeout=30)
    lines = [json.loads(x) for x in kept.file_for(1795046400.0).read_text().splitlines()]
    assert [(l["model"], l["status"]) for l in lines] == [("known", 200), ("unknown", 500)]
    assert lines[0]["where"] == "cuda:0 28/28 layers" and lines[1]["where"] is None
    assert lines[0]["held"] == [{"name": "known", "size": 2 * 2 ** 30, "idle_seconds": 0.0}]
    assert lines[0]["house_mb"] == 3072.0 and lines[0]["path"] == "/api/chat"
    print("\n  [OK] two asks, two residency lines: model, status, where, held, house size")


def test_a_line_that_cannot_be_written_does_not_stop_the_house(tmp_path):
    """Intention: a folder that is a file -> note() says False, raises nothing."""
    (tmp_path / "house").write_text("x", encoding="utf-8")
    assert Residency(tmp_path, own=lambda: 0).note("/api/chat", "m", 200, "cpu", []) is False
    print("\n  [OK] an unwritable record leaves the house answering")


def test_each_line_names_its_house_process_and_when_the_ask_came_in(tmp_path):
    """Intention (BUILD_LOG 1974; Codex-521's condition): a line is tied to its own house PID and request time.
    The clock gives 100.0 when the ask comes in and 107.5 when it is answered; the house is PID 4242."""
    stop = _Asks(1)
    ticks = iter([100.0, 107.5])
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: next(ticks), pid=4242)
    serving = threading.Thread(target=server.serve, args=(tmp_path, tmp_path, _House(stop), stop, _Board(),
                                                          _Unfenced(), kept), daemon=True)
    serving.start()
    address = server.address_file(tmp_path)
    for _ in range(200):
        if address.exists():
            break
        threading.Event().wait(0.05)
    port = json.loads(address.read_text())["port"]
    assert _post(port, {"model": "known", "prompt": "hello"}) == 200
    serving.join(timeout=30)
    line = json.loads(kept.file_for(107.5).read_text().splitlines()[0])
    assert line["pid"] == 4242 and line["asked_at"] == 100.0 and line["at"] == 107.5
    print("\n  [OK] the line names house PID 4242, asked at 100.0, answered at 107.5")
