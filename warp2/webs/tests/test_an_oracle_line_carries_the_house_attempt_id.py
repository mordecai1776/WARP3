# WARP3/warp2/webs/tests/test_an_oracle_line_carries_the_house_attempt_id.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_an_oracle_line_carries_the_house_attempt_id.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{client,server,residency}.py, warp2/models/
#              {roster,fleet}.py, warp2/chat_learning/asking.py,
#              warp2/webs/oracle.py.
#  Description:
#    The second half of request ids (BUILD_LOG 2250; the first half is 2249).
#    The id the house client mints for one attempt is carried up through the
#    roster (on the Unreachable a timeout raises, and on the ask as
#    last_request_id), through the fleet (request_id_of) and ask_why_id, onto
#    the oracle's tried line. The tried line says "pending" while the house
#    has not written its line for that id; the house's late line is then
#    found by that id alone (house_said), never by the nearest time.
#    All fail on the old code: no id went past the house client.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    (Codex 613/615 via Muse 2408/2413: the SAME attempt id survives a timeout
#    through roster / ask_why into oracle.tried; a later house row is joined
#    only by that id and stays pending before it arrives.)
# ============================================================================
from __future__ import annotations

import json
import threading
import time

from warp2.house import client as house_client
from warp2.house import server
from warp2.house.residency import PENDING, Residency, house_said, line_for


class _Stop:
    """Intention: the house serves until `n` asks have been answered."""

    def __init__(self, n):
        self.n, self.done = n, 0

    def raised(self):
        return self.done >= self.n


class _SlowHouse:
    """Intention: a house that answers a chat only after `slow` seconds, whatever the asker's wait."""

    def __init__(self, stop, slow, said='{"belongs": true}'):
        self.stop, self.slow, self.said = stop, slow, said

    def chat(self, name, prompt, tokens, wait=0.0):
        time.sleep(self.slow)
        self.stop.done += 1
        return {"model": name, "content": self.said, "where": "cpu"}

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


class _Patience:
    """Intention: a fixed wait for every model; what ran out and what answered is counted."""

    def __init__(self, wait):
        self.wait, self.out, self.ok = wait, 0, 0

    def call_budget(self, name):
        return self.wait

    def ran_out(self, name):
        self.out += 1

    def answered(self, name, took=None):
        # Intention (BUILD_LOG 2937): the same call as warp2/models/patience.py Patience.answered(name, took) -
        # the roster now passes how long the answer took, and this stand-in must take it as the real one does.
        self.ok += 1


class _Store:
    def assert_fact(self, *a, **k): pass


class _Tagnet:
    store = _Store()

    def register(self, name): pass


def _serve(tmp_path, house, stop, monkeypatch):
    """Intention: a real house server on a free port; every HouseClient made after this asks it."""
    kept = Residency(tmp_path, own=lambda: 0, clock=time.time)
    serving = threading.Thread(target=server.serve, args=(tmp_path, tmp_path, house, stop, _Board(), _Unfenced(),
                                                          kept), daemon=True)
    serving.start()
    address = server.address_file(tmp_path)
    for _ in range(200):
        if address.exists():
            break
        threading.Event().wait(0.05)
    port = json.loads(address.read_text())["port"]
    monkeypatch.setattr(house_client, "give_card_back", lambda: True)
    monkeypatch.setattr(house_client.HouseClient, "_base", lambda self: f"http://127.0.0.1:{port}")
    return serving


def _fleet(tmp_path, wait):
    """Intention: a real fleet with one house model asked through the roster's own house ask."""
    from warp2.models.fleet import Fleet
    from warp2.models.roster import _house
    fleet = Fleet(_Tagnet())
    fleet.enlist("granite", _house(tmp_path, tmp_path, "granite", {"max_tokens": 8}, _Patience(wait)))
    return fleet


def _web(state):
    """Intention: one web 'w' with three members in a scratch state folder."""
    from warp2.webs.home import db
    con = db(state)
    with con:
        con.execute("INSERT INTO web VALUES ('w', 'use', 'hub', 3, 0, 0, 0, 0)")
        for s, k in (("a", 1.0), ("b", 0.9), ("c", 0.1)):
            con.execute("INSERT INTO member VALUES ('w', ?, ?)", (s, k))
    con.close()


def test_a_timed_out_house_ask_keeps_its_id_through_the_roster(tmp_path, monkeypatch):
    """Intention: the Unreachable a house timeout raises carries the attempt's id, and the ask keeps it too."""
    from warp2.chat_learning.asking import ask_why_id
    stop = _Stop(1)
    serving = _serve(tmp_path, _SlowHouse(stop, 1.5), stop, monkeypatch)
    fleet = _fleet(tmp_path, 0.3)
    text, why, sent = ask_why_id(fleet, "granite", "slow")
    serving.join(timeout=30)
    assert text == "" and why.startswith("Unreachable")
    assert sent and sent == fleet.request_id_of("granite")
    assert line_for(tmp_path, sent)["request_id"] == sent
    print("\n  [OK] a house timeout's id comes up through the roster and the fleet, unchanged")


def test_an_answered_house_ask_gives_its_id(tmp_path, monkeypatch):
    """Intention: an answer gives the id of the attempt that answered, the one on the house's line."""
    from warp2.chat_learning.asking import ask_why_id
    stop = _Stop(1)
    serving = _serve(tmp_path, _SlowHouse(stop, 0.0, "yes"), stop, monkeypatch)
    fleet = _fleet(tmp_path, 30.0)
    text, why, sent = ask_why_id(fleet, "granite", "quick")
    serving.join(timeout=30)
    assert text == "yes" and why == ""
    assert sent and house_said(tmp_path, sent) == "200"
    print("\n  [OK] an answered house ask carries the id of its own line")


def test_the_oracle_tried_line_is_pending_then_joined_by_id(tmp_path, monkeypatch):
    """Intention (Codex 615): the same id survives a timeout into oracle.tried; the late house row is joined
    only by that id, and the tried line says pending before it arrives."""
    from warp2.webs import oracle
    state = tmp_path
    _web(state)
    stop = _Stop(1)
    serving = _serve(tmp_path, _SlowHouse(stop, 1.5), stop, monkeypatch)
    fleet = _fleet(tmp_path, 0.3)
    tried = []
    answer, answered = oracle.by_models(state, fleet, "w", "hub", "c", tried=tried)
    assert answer is None and answered == 0
    [line] = tried
    sent = line["request_id"]
    assert sent and line["got"] == "error" and line["house"] == PENDING
    # Intention: a house line written nearer in time but for another id is never taken for this one.
    Residency(tmp_path, own=lambda: 0, clock=time.time).note("/api/chat", "granite", 200, "cpu", [],
                                                              request_id="someone-else")
    assert house_said(tmp_path, sent) == PENDING
    serving.join(timeout=30)
    late = line_for(tmp_path, sent)
    assert late is not None and late["request_id"] == sent and late["status"] == 200
    assert house_said(tmp_path, sent).startswith("200")
    print("\n  [OK] oracle.tried keeps the house id; pending until the house's own line for it arrives")


def test_a_model_with_no_ids_keeps_its_tried_line_as_it_was(tmp_path):
    """Intention: a fleet or model that keeps no ids adds nothing to the tried line."""
    from warp2.webs import oracle

    class _Plain:
        def names(self):
            return ["plain"]

        def ask(self, model, prompt):
            return '{"belongs": true}'

    _web(tmp_path)
    tried = []
    oracle.by_models(tmp_path, _Plain(), "w", "hub", "c", tried=tried)
    assert tried and set(tried[0]) == {"model", "seconds", "got", "error"}
    print("\n  [OK] no id, no id keys")
