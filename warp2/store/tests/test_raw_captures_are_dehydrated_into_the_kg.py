# WARP3/warp2/store/tests/test_raw_captures_are_dehydrated_into_the_kg.py
# Pathway   : KG / raw capture dehydration tests.
# Used by   : pytest (targeted; small fixtures only).
# Uses      : warp2/store/raw_captures.py, warp2/store/store.py, projects/behemoth_eye/eye/in_flight_capture.py.
# Description: a capture generation goes into the KG as tags, comes back byte for byte, and only then is its
#              original compressed; nothing unverified is ever let go.
# User intention (Andrew, 2026-11-01): "Things are dehydrated into tags. It keeps everything but goes into that
#   form." "the exact knowledge should go into the kg in dehydrated tags and the original should either be deleted
#   or compressed depending on importance."
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

from projects.behemoth_eye.eye.in_flight_capture import InFlightCapture
from warp2.store import raw_captures
from warp2.store.store import Store, store_home


def _records():
    # A field over the store's inline limit (goes to the evidence), small ones (stay in the tag), and text a
    # careless round trip would change: non-ASCII, escapes, nesting, floats, empties.
    return {
        "parents_counts": {f"node_{i}": {"p": i, "q": [i, i * 0.5]} for i in range(600)},
        "cycles_count": 7,
        "stop_reason": "settled — ünïcode \"quoted\" \\ back",
        "first_strength": {"a": 0.1, "b": 1e-9},
        "together": [],
        "birth_config": {},
    }


def _capture(tmp_path, **kw):
    state = tmp_path / "state"
    return state, InFlightCapture(archive_dir=state / "archive" / "raw_capture", child_mark="t", **kw)


def test_a_published_generation_comes_back_from_the_kg_byte_for_byte_and_its_original_is_compressed(tmp_path):
    state, capture = _capture(tmp_path, pace_seconds=0.0, kg_state=tmp_path / "state")
    records = _records()
    ack = capture.maybe_capture_paced("cas1", "p", "b", 3, compact_records=records,
                                      tag_summary={"tags": 2}, force=True)
    want = json.dumps(records, separators=(",", ":"), sort_keys=True).encode("utf-8")
    gen = Path(ack["target_directory"])
    assert ack["kg_subject"] == "eye:cascade:cas1:capture:1"
    assert not (gen / "compact_records.json").exists()
    assert gzip.decompress((gen / "compact_records.json.gz").read_bytes()) == want

    store = Store(store_home(state), run="read")
    back = raw_captures.rehydrate(store, ack["kg_subject"])
    assert back["records"] == want
    assert back["manifest"] == (gen / "manifest.json").read_bytes()
    assert back["tag_summary"] == (gen / "tag_summary.json").read_bytes()
    assert hashlib.sha256(back["records"]).hexdigest() == json.loads(
        (gen / "manifest.json").read_text())["payloads"]["compact_records"]["sha256"]
    assert ack["kg_subject"] in [f["object"] for f in store.current(subject="eye:cascade:cas1", relation="contains")]
    # The readers of the archive still see the generation, through its compressed payload.
    assert [g["generation"] for g in capture.list_generations()] == [1]
    log = [json.loads(line) for line in (state / "archive" / raw_captures.LOG_NAME).read_text().splitlines()]
    assert log[-1]["action"] == "compressed" and log[-1]["sha256"] == hashlib.sha256(want).hexdigest()
    store.close()


def test_the_backlog_settles_old_generations_newest_of_each_cascade_first(tmp_path, monkeypatch):
    state, capture = _capture(tmp_path, pace_seconds=0.0)  # no KG: written as before this
    for n, cas in enumerate(["aa", "aa", "bb"]):
        capture.maybe_capture_paced(cas, "p", "b", n, compact_records={**_records(), "cycles_count": n},
                                    tag_summary={}, force=True)
    archive = state / "archive" / "raw_capture"
    order = [entry.name.split("_")[1] for entry, _ in raw_captures.backlog_order(archive)]
    assert order[-1] == "000001" and set(order[:2]) == {"000002", "000003"}
    monkeypatch.setattr(raw_captures.time, "sleep", lambda s: None)
    monkeypatch.setattr(raw_captures, "LIVE_SECONDS", 0.0)
    summary = raw_captures.backlog(state, limit=10, out=lambda line: None)
    assert summary["settled"] == 3 and summary["failed"] == 0
    store = Store(store_home(state), run="read")
    for entry in archive.iterdir():
        manifest = json.loads((entry / "manifest.json").read_text())
        subject = raw_captures.capture_subject(manifest["cascade_id"], manifest["generation"])
        assert raw_captures.rehydrate(store, subject)["records"] == gzip.decompress(
            (entry / "compact_records.json.gz").read_bytes())
    store.close()
    assert raw_captures.backlog(state, out=lambda line: None)["settled"] == 0  # done is not done twice


def test_a_generation_the_kg_does_not_hold_is_never_let_go(tmp_path):
    state, capture = _capture(tmp_path, pace_seconds=0.0)  # no KG, so nothing verified
    capture._room_bytes = 1
    for n in range(3):
        capture.maybe_capture_paced("cc", "p", "b", n, compact_records={"n": n}, tag_summary={}, force=True)
    assert len(list((state / "archive" / "raw_capture").iterdir())) == 3


def test_past_its_room_only_verified_generations_go_and_each_is_logged(tmp_path):
    state, capture = _capture(tmp_path, pace_seconds=0.0, kg_state=tmp_path / "state")
    capture._room_bytes = 1
    for n in range(3):
        capture.maybe_capture_paced("dd", "p", "b", n, compact_records={"n": n}, tag_summary={}, force=True)
    left = [entry.name for entry in (state / "archive" / "raw_capture").iterdir()]
    assert len(left) == 1  # the newest stays
    log = [json.loads(line) for line in (state / "archive" / raw_captures.LOG_NAME).read_text().splitlines()]
    assert [row["action"] for row in log].count("deleted") == 2
    store = Store(store_home(state), run="read")
    for g in (1, 2):  # what was let go is still in the KG, whole
        assert raw_captures.rehydrate(store, raw_captures.capture_subject("dd", g))["records"] == json.dumps(
            {"n": g - 1}, separators=(",", ":")).encode()
    store.close()
