# Pathway: projects/behemoth_eye/eye/tests/test_the_web_key_names_the_inputs_that_moved.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: eye/concept_web_key.py (WebKey, KeptWeb, inputs_moved), eye/key_receipt.py; json, hashlib, pathlib.
# Description: BUILD_LOG 2222 (Grok 743 via Muse 2286). When the concept web's key moves, the save's receipt in
#   save_keys.jsonl names which labelled inputs moved, each with its digest before and after, from digests kept in
#   the key record - so "why did the key move" is read, not inferred from counts. Before any digests were kept the
#   receipt says None (unknown), never {} (nothing). Fails on the old code: WebKey had no inputs, mark() and
#   receipt() took none, and no receipt carried inputs_moved.
# User intention: Andrew, 2026-10-25: say what you SEE vs what was inferred.
"""Intention: a moved concept-web key names the inputs that moved it."""
import hashlib
import json
from pathlib import Path

from projects.behemoth_eye.eye.concept_web_key import KeptWeb, WebKey, inputs_moved


def lines(home: Path):
    """Intention: the receipts kept beside the Eye, in order."""
    return [json.loads(x) for x in (home / "save_keys.jsonl").read_text(encoding="utf-8").splitlines()]


def test_each_input_has_its_own_digest():
    key = WebKey(parts=None)
    key._put_json("nodes", [1, 2])
    key._put("counts", b"abc")
    assert key.inputs["counts"] == hashlib.sha256(b"abc").hexdigest()
    assert set(key.inputs) == {"nodes", "counts"}


def test_inputs_moved_names_only_what_moved_and_none_when_unknown():
    assert inputs_moved(None, {"a": "1"}) is None
    assert inputs_moved({"a": "1", "b": "2"}, {"a": "1", "b": "3"}) == {"b": ["2", "3"]}
    assert inputs_moved({"a": "1"}, {"a": "1", "c": "9"}) == {"c": [None, "9"]}
    assert inputs_moved({"a": "1"}, {"a": "1"}) == {}


def test_a_moved_key_receipt_names_the_inputs(tmp_path: Path):
    web = tmp_path / "concept_web.json"
    web.write_bytes(b"{}")
    kept = KeptWeb(web)
    first = {"nodes": "n1", "groups": "g1"}
    action, reason = kept.decide("k1")
    kept.mark("k1", checked=False, moved=True, inputs=first)
    kept.receipt("k1", action, reason, True, inputs=first)
    second = {"nodes": "n2", "groups": "g1"}
    action, reason = kept.decide("k2")
    assert (action, reason) == ("made", "key moved")
    kept.mark("k2", checked=False, moved=True, inputs=second)
    kept.receipt("k2", action, reason, True, inputs=second)
    action, reason = kept.decide("k2")
    kept.left_alone()
    kept.receipt("k2", action, reason, None, inputs=second)
    got = lines(tmp_path)
    assert got[0]["inputs_moved"] is None
    assert got[1]["inputs_moved"] == {"nodes": ["n1", "n2"]}
    assert got[2]["action"] == "kept" and got[2]["inputs_moved"] == {}
    assert json.loads((tmp_path / "concept_web.json.key.json").read_text())["inputs"] == second


def test_the_save_hands_the_key_inputs_to_the_kept_web():
    source = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    at = source.index('kept = KeptWeb(self.home / "concept_web.json")')
    below = source[at:at + 1400]
    assert "kept.inputs = web_key.inputs" in below
    assert below.index("kept.inputs = web_key.inputs") < below.index("kept.mark(key")


def test_inputs_set_on_the_kept_web_reach_mark_and_receipt(tmp_path: Path):
    web = tmp_path / "concept_web.json"
    web.write_bytes(b"{}")
    kept = KeptWeb(web)
    kept.inputs = {"a": "1"}
    action, reason = kept.decide("k1")
    kept.mark("k1", checked=False, moved=True)
    kept.receipt("k1", action, reason, True)
    kept = KeptWeb(web)
    kept.inputs = {"a": "2"}
    action, reason = kept.decide("k2")
    kept.mark("k2", checked=False, moved=True)
    kept.receipt("k2", action, reason, True)
    assert lines(tmp_path)[1]["inputs_moved"] == {"a": ["1", "2"]}
