# WARP3/projects/behemoth_eye/eye/tests/test_a_moved_web_key_waits_its_earned_gap.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_moved_web_key_waits_its_earned_gap.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye/concept_web_key.py (KeptWeb); eye/save_pace.py (save_share, through the env).
#  Description:
#    BUILD_LOG 2444. Measured 2026-11-29/30 (state/models/eye/save_phases.jsonl):
#    every train_eye save whose web key moved made the 720 MB concept_web.json
#    again in ~150 s, even 8-17 min after the last make; no code reads it back.
#    A moved key now waits out the web's earned gap - the last make's
#    measured seconds times (1 - share) / share, kept in the key record - and
#    is made once the gap has passed, when the file is not the one written
#    with the key, or when no make was timed.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time."
# ============================================================================
from __future__ import annotations

import json
import time

from projects.behemoth_eye.eye.concept_web_key import KeptWeb


def _made(tmp_path, seconds):
    """Intention: a web file on disk and its key record, as a timed make leaves them."""
    web = tmp_path / "concept_web.json"
    web.write_text("{}", encoding="utf-8")
    KeptWeb(web).mark("old", seconds=seconds)
    return web


def test_a_moved_key_soon_after_a_make_waits(tmp_path, monkeypatch):
    """Intention: 100 s to make at share 0.1 earns a 900 s gap; a moved key right after waits."""
    monkeypatch.setenv("WARP3_EYE_SAVE_SHARE", "0.1")
    web = _made(tmp_path, 100.0)
    kept = KeptWeb(web)
    action, reason = kept.decide("new")
    assert action == "waited", reason
    assert 800 < kept.wait_left() <= 900


def test_a_moved_key_after_the_gap_is_made(tmp_path, monkeypatch):
    """Intention: once the earned gap has passed, the moved key makes the web."""
    monkeypatch.setenv("WARP3_EYE_SAVE_SHARE", "0.1")
    web = _made(tmp_path, 100.0)
    record_path = web.with_name(web.name + ".key.json")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["made_at"] = time.time() - 901
    record_path.write_text(json.dumps(record), encoding="utf-8")
    assert KeptWeb(web).decide("new") == ("made", "key moved")


def test_a_changed_file_or_an_untimed_make_is_made(tmp_path, monkeypatch):
    """Intention: the wait holds only for the file written with the kept key, and only after a timed make."""
    monkeypatch.setenv("WARP3_EYE_SAVE_SHARE", "0.1")
    web = _made(tmp_path, 100.0)
    web.write_text('{"changed": 1}', encoding="utf-8")
    assert KeptWeb(web).decide("new")[0] == "made"
    untimed = tmp_path / "untimed"
    untimed.mkdir()
    assert KeptWeb(_made(untimed, None)).decide("new") == ("made", "key moved")


def test_the_same_key_is_still_kept(tmp_path, monkeypatch):
    """Intention: the old rule stands - the same key and file leave the web alone."""
    monkeypatch.setenv("WARP3_EYE_SAVE_SHARE", "0.1")
    web = _made(tmp_path, 100.0)
    assert KeptWeb(web).decide("old")[0] == "kept"
