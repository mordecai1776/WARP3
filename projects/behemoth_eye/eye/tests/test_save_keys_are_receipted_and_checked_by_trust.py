# Pathway: projects/behemoth_eye/eye/tests/test_save_keys_are_receipted_and_checked_by_trust.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: eye/key_receipt.py, eye/concept_web_key.py (KeptWeb), eye/hierarchy/kept_relations.py and the hierarchy
#   test's Book and write helpers; json, importlib.
# Description: BUILD_LOG 2215 (Codex 580 / Muse 2262). Every keyed save writes one receipt in save_keys.jsonl
#   (loaded build, prior and current key, match, action, reason; moved on a cross-check), and the gap before a
#   cross-check is earned: 1 with no clean check behind it, doubled by each clean check, back to 1 after a miss.
#   Fails on the old code: there was no key_receipt.py, no receipt, and the gap was the set CHECK_EVERY = 10.
# User intention: Andrew, 2026-10-24: temperatures, not bars - settings that move with what is measured.
"""Intention: a save's key, action and reason can be read from its receipt, not guessed from its timing."""
import importlib
import json
import re
from pathlib import Path

from projects.behemoth_eye.eye import key_receipt
from projects.behemoth_eye.eye.concept_web_key import KeptWeb

hier = importlib.import_module("projects.behemoth_eye.eye.tests.test_hierarchy_relations_are_kept_when_nothing_moved")


def lines(home: Path):
    """Intention: the receipts kept beside the Eye, in order."""
    return [json.loads(x) for x in (home / "save_keys.jsonl").read_text(encoding="utf-8").splitlines()]


def test_the_gap_is_earned_by_clean_checks_and_lost_by_a_miss():
    assert [key_receipt.gap(c) for c in (0, 1, 2, 3)] == [1, 2, 4, 8]
    assert key_receipt.check_due({"skipped": 1}) and not key_receipt.check_due({"skipped": 0})
    assert not key_receipt.check_due({"skipped": 3, "clean": 2}) and key_receipt.check_due({"skipped": 4, "clean": 2})
    assert key_receipt.clean_after({"clean": 2}, checked=True, moved=False) == 3
    assert key_receipt.clean_after({"clean": 2}, checked=True, moved=True) == 0
    assert key_receipt.clean_after({"clean": 2}, checked=False, moved=True) == 2
    assert re.fullmatch(r"[0-9a-f]{16}", key_receipt.LOADED_BUILD)


def test_the_concept_web_says_what_each_save_did_and_why(tmp_path: Path):
    web = tmp_path / "concept_web.json"
    web.write_bytes(b"{}")
    kept = KeptWeb(web)
    steps = []
    for key in ("k", "k", "k", "j"):
        action, reason = kept.decide(key)
        steps.append((action, reason))
        if action == "kept":
            kept.left_alone()
            moved = None
        else:
            moved = False
            kept.mark(key, checked=action == "checked", moved=moved)
        kept.receipt(key, action, reason, moved)
    assert [a for a, _ in steps] == ["made", "kept", "checked", "made"]
    assert steps[0][1] == "no key kept" and steps[3][1] == "key moved"
    got = lines(tmp_path)
    assert [g["action"] for g in got] == ["made", "kept", "checked", "made"]
    assert [g["match"] for g in got] == [False, True, True, False]
    assert got[1]["prior_key"] == "k" and got[3]["prior_key"] == "k" and got[3]["key"] == "j"
    assert got[2]["moved"] is False and "moved" not in got[1]
    assert all(g["build"] == key_receipt.LOADED_BUILD and g["part"] == "concept_web" for g in got)
    # A clean check earned a longer gap; the key moving does not take it away.
    assert got[2]["clean"] == 1 and got[3]["clean"] == 1 and got[3]["gap"] == 2
    # A file not the one written is named as the reason.
    web.write_bytes(b'{"x": 1}')
    assert kept.decide("j") == ("made", "file not the one written with the key")


def test_hierarchy_saves_are_receipted_per_side_and_a_miss_resets_the_gap(tmp_path: Path):
    book = hier.Book()
    for stamp in (1.0, 2.0, 3.0):
        hier.write(tmp_path, book, stamp=stamp)
    got = [g for g in lines(tmp_path) if g["part"] == "hierarchy:concepts"]
    assert [g["action"] for g in got] == ["made", "kept", "checked"]
    assert got[0]["reason"] == "no key kept" and got[1]["reason"] == "same key, file and stretch"
    assert got[2]["moved"] is False and got[2]["clean"] == 1
    assert {g["part"] for g in lines(tmp_path)} == {"hierarchy:concepts", "hierarchy:actions"}
    # A cross-check that finds the rows different under the same key: a miss, and the gap is back to 1.
    record = json.loads((tmp_path / "hierarchy_relations.key.json").read_text())
    record["concepts"]["skipped"] = 2
    record["concepts"]["sha256"] = "0" * 64
    (tmp_path / "hierarchy_relations.key.json").write_text(json.dumps(record))
    hier.write(tmp_path, book, stamp=4.0)
    last = [g for g in lines(tmp_path) if g["part"] == "hierarchy:concepts"][-1]
    assert last["action"] == "checked" and last["moved"] is True and last["clean"] == 0 and last["gap"] == 1
    assert (tmp_path / "hierarchy_relations.key_misses.jsonl").exists()
