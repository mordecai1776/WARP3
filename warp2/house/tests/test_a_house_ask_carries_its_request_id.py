# WARP3/warp2/house/tests/test_a_house_ask_carries_its_request_id.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_ask_carries_its_request_id.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{client,server,residency}.py.
#  Description:
#    Each house ask gets its own id, minted by the asker before it is sent.
#    The house keeps that id, unchanged, on its residency line; the asker
#    keeps it too (last_request_id, and .request_id on a timeout or error).
#    So an ask the asker gave up on (a timeout) is joined to the house's late
#    line by the id alone - never by the nearest time. A line with no id
#    sent carries none. (All fail on the old code: no id was minted, sent
#    or kept.) BUILD_LOG 2249.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    (Codex 613 via Muse 2408/2410: per-attempt id, logged unchanged on the
#    house residency line, carried on the timeout/error; isolated
#    timeout-then-late-residency test; no nearest-time join.)
# ============================================================================
from __future__ import annotations

import json
import threading
import time

import pytest

from warp2.house import client as house_client
from warp2.house import server
from warp2.house.residency import Residency


class _Asks:
    """A stop raised after `n` POSTs have been answered."""

    def __init__(self, n):
        self.n, self.done = n, 0

    def raised(self):
        return self.done >= self.n


class _SlowHouse:
    """Intention: a house that answers a chat only after `slow` seconds, whatever the asker's wait."""

    def __init__(self, stop, slow):
        self.stop, self.slow = stop, slow

    def chat(self, name, prompt, tokens, wait=0.0):
        time.sleep(self.slow)
        self.stop.done += 1
        return {"model": name, "content": "late", "where": "cpu"}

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


def _serve(tmp_path, house, stop):
    """Intention: a real house server on a free port, with its own residency; (thread, port, residency)."""
    kept = Residency(tmp_path, own=lambda: 0, clock=time.time)
    serving = threading.Thread(target=server.serve, args=(tmp_path, tmp_path, house, stop, _Board(), _Unfenced(),
                                                          kept), daemon=True)
    serving.start()
    address = server.address_file(tmp_path)
    for _ in range(200):
        if address.exists():
            break
        threading.Event().wait(0.05)
    return serving, json.loads(address.read_text())["port"], kept


def _lines(kept):
    """Intention: every residency line the house wrote."""
    return [json.loads(x) for f in sorted(kept.folder.glob("*.jsonl")) for x in f.read_text().splitlines()]


def test_note_keeps_the_request_id_unchanged(tmp_path):
    """Intention: an id given is kept as given; no id given, no id written."""
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: 1795046400.0)
    assert kept.note("/api/chat", "m", 200, "cpu", [], request_id="a1b2c3") is True
    assert kept.note("/api/chat", "m", 200, "cpu", []) is True
    lines = _lines(kept)
    assert lines[0]["request_id"] == "a1b2c3"
    assert "request_id" not in lines[1]
    print("\n  [OK] the residency line keeps the asker's id unchanged, and none when none was sent")


def test_each_attempt_gets_its_own_id_and_the_house_keeps_it(tmp_path, monkeypatch):
    """Intention: two asks -> two different ids; each is on its own residency line, and the client knows the last."""
    stop = _Asks(2)
    serving, port, kept = _serve(tmp_path, _SlowHouse(stop, 0.0), stop)
    monkeypatch.setattr(house_client, "give_card_back", lambda: True)
    asker = house_client.HouseClient(tmp_path, tmp_path)
    monkeypatch.setattr(asker, "_base", lambda: f"http://127.0.0.1:{port}")
    assert asker.chat("m", "one") == "late"
    first = asker.last_request_id
    assert asker.chat("m", "two") == "late"
    second = asker.last_request_id
    serving.join(timeout=30)
    assert first and second and first != second
    assert [line.get("request_id") for line in _lines(kept)] == [first, second]
    print("\n  [OK] one id per attempt; the house keeps each on its own line")


def test_a_timed_out_ask_meets_its_late_line_by_id(tmp_path, monkeypatch):
    """Intention: the asker gives up at its wait; the house answers later; the timeout and the late line share one id."""
    stop = _Asks(1)
    serving, port, kept = _serve(tmp_path, _SlowHouse(stop, 1.5), stop)
    monkeypatch.setattr(house_client, "give_card_back", lambda: True)
    asker = house_client.HouseClient(tmp_path, tmp_path, wait=0.3)
    monkeypatch.setattr(asker, "_base", lambda: f"http://127.0.0.1:{port}")
    with pytest.raises(OSError) as ended:
        asker.chat("m", "slow")
    gave_up = getattr(ended.value, "request_id", "")
    serving.join(timeout=30)
    lines = _lines(kept)
    assert gave_up and gave_up == asker.last_request_id
    assert len(lines) == 1 and lines[0]["request_id"] == gave_up
    print("\n  [OK] a timed-out ask and the house's late line are joined by the one id")
