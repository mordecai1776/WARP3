# WARP3/warp2/house/tests/test_the_ask_in_flight_is_named.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_the_ask_in_flight_is_named.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{client,asking_now}.py, warp2/make/judges.py.
#  Description:
#    While a house ask is in flight, state/house/asking/<pid>.json names its
#    request id, door and model, with no end; when it ends the same file says
#    how and after how long. A new ask gets a new id in the same file, so one
#    long request is told from many slow ones. While a panel judges,
#    state/work/judging_now/<pid>.json says who has been heard, who is being
#    asked, and who is left; nothing is said done until the verdict is in.
#    (All fail on the old code: neither file was written.) BUILD_LOG 2612.
#  User intention (Andrew, 2026-10-16): "get everything in working order."
#    Codex 773 via Muse 3065: name the active house request id and the
#    remaining panel work in the sweep's record.
# ============================================================================
from __future__ import annotations

import io
import json
import os

import pytest

from warp2.house import client as house_client


class _Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _client(tmp_path, seen):
    """Intention: a client whose house is always there, and whose opener looks at the in-flight note as it asks."""
    note = tmp_path / "house" / "asking" / f"{os.getpid()}.json"

    def opener(request, **timed):
        if request.full_url.endswith("/api/ps"):
            return _Answer(b"{}")
        seen.append(json.loads(note.read_text(encoding="utf-8")))
        if json.loads(request.data)["prompt"] == "fail":
            raise TimeoutError("timed out")
        return _Answer(json.dumps({"message": {"content": "yes"}}).encode("utf-8"))

    made = house_client.HouseClient(tmp_path, tmp_path, opener=opener)
    made._base = lambda: "http://127.0.0.1:1"
    return made, note


def test_the_ask_in_flight_names_its_id_and_ends(tmp_path):
    seen = []
    made, note = _client(tmp_path, seen)
    assert made.chat("granite", "hello") == "yes"
    during = seen[0]
    assert during["request_id"] == made.last_request_id and during["model"] == "granite"
    assert during["door"] == "/api/chat" and during["ended"] is None
    after = json.loads(note.read_text(encoding="utf-8"))
    assert after["request_id"] == during["request_id"] and after["outcome"] == "answered"
    assert after["ended"] is not None and after["seconds"] >= 0


def test_a_new_ask_is_a_new_id_and_a_failed_one_says_why(tmp_path):
    seen = []
    made, note = _client(tmp_path, seen)
    made.chat("granite", "hello")
    first = made.last_request_id
    with pytest.raises(TimeoutError):
        made.chat("granite", "fail")
    after = json.loads(note.read_text(encoding="utf-8"))
    assert after["request_id"] != first and after["request_id"] == made.last_request_id
    assert after["outcome"].startswith("TimeoutError")


def test_the_panel_says_heard_asking_and_left(tmp_path):
    from warp2.make import judges as judges_mod
    from warp2.make.ledger import make_ledger
    looked = []
    note = tmp_path / "work" / "judging_now" / f"{os.getpid()}.json"

    class _Fleet:
        def names(self):
            return ["a", "b", "c"]

    def fake_ask(fleet, model, prompt):
        looked.append(json.loads(note.read_text(encoding="utf-8")))
        return '{"score": 0.9, "right": true, "tags": ["fine"], "why": "it works", "wrong_items": []}'

    panel = judges_mod.Judges(_Fleet(), make_ledger(tmp_path), state_dir=tmp_path)
    panel.pool = lambda maker, level: ["a", "b", "c"]
    panel._reading = lambda model, asked: (None, True)
    panel._sight = lambda paths: {}
    panel.eye_votes = lambda *a, **k: {}
    panel._keep = lambda *a, **k: None
    old = judges_mod.ask
    judges_mod.ask = fake_ask
    try:
        panel.judge("whole", "a file", "code", ["it works"], everyone=True, target="projects/x.py")
    finally:
        judges_mod.ask = old
    assert looked[0]["asking"] == "a" and looked[0]["left"] == ["b", "c"] and looked[0]["heard"] == []
    assert looked[1]["asking"] == "b" and looked[1]["heard"] == ["a"] and looked[1]["done"] is False
    end = json.loads(note.read_text(encoding="utf-8"))
    assert end["target"] == "projects/x.py" and end["done"] is True
    assert end["heard"] == ["a", "b", "c"] and end["left"] == []
