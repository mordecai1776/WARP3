# WARP3/warp2/control/tests/test_the_eye_is_started_again_only_when_asked_and_all_of_the_old_one_is_kept.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_the_eye_is_started_again_only_when_asked_and_all_of_the_old_one_is_kept.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/control/eye_reset.py (take, EyeReset); (stdlib) json.
#  Description:
#    With no request nothing is touched. With a request the Eye's whole folder is moved aside - every file of it
#    there, byte for byte - a new folder is made holding only the list of names not to teach on arrays, the
#    record of walked blocks is moved aside too, what was done is written down, and the request is taken away so
#    it is done once. An Eye that was never made is still started (an empty folder), and nothing is lost.
#  User intention (Andrew, 2026-12-03 20:16): every concept "not trained on dehydrated forms is useles ... any
#    place they are left in will poision the network". Standing rule: nothing is thrown away.
# ============================================================================
from __future__ import annotations

import json

from warp2.control import eye_reset


def _old_eye(state):
    """Intention: a stand-in old Eye - networks in folders, a links book, the set-aside list, walked blocks."""
    home = state / "models" / "eye"
    (home / "pairs_small" / "book").mkdir(parents=True)
    (home / "pairs_small" / "book" / "page-01.bin").write_bytes(b"old networks" * 100)
    (home / "parts.json").write_text(json.dumps({"pictures": {}, "blocks: text": {}}))
    (home / "prerequisites.json").write_text(json.dumps({"links": {"a": ["b"]}}))
    (home / "set_aside_parts.json").write_text(json.dumps({"parts": {"pictures": {"why": "arrays"}}}))
    (state / "models" / "pairs").mkdir(parents=True)
    (state / "models" / "pairs" / "blocks_walked.json").write_text(json.dumps({"text": 9}))
    (state / "control").mkdir(parents=True, exist_ok=True)
    return home


def test_with_no_request_nothing_is_touched(tmp_path):
    """Intention: the runner starts thousands of times; only an asked-for start-again moves the Eye."""
    home = _old_eye(tmp_path)
    assert eye_reset.take(tmp_path) is None
    assert (home / "parts.json").is_file() and not (tmp_path / "models" / "eye_set_aside").exists()


def test_a_request_moves_the_whole_old_eye_aside_and_starts_a_new_one(tmp_path):
    """Intention: all of the old Eye kept, none of it in the new one but the names not to teach on arrays."""
    home = _old_eye(tmp_path)
    (tmp_path / "control" / eye_reset.REQUEST).write_text(json.dumps({"why": "the old form", "who": "test"}))
    done = eye_reset.take(tmp_path)
    kept = tmp_path / "models" / "eye_set_aside" / done["when"]
    assert done["old_eye_kept_at"] == str(kept) and done["why"] == "the old form"
    assert (kept / "pairs_small" / "book" / "page-01.bin").read_bytes() == b"old networks" * 100
    assert json.loads((kept / "parts.json").read_text()) == {"pictures": {}, "blocks: text": {}}
    assert (kept / "prerequisites.json").is_file() and (kept / "set_aside_parts.json").is_file()
    assert sorted(p.name for p in home.iterdir()) == ["dehydrated_only.json", "set_aside_parts.json"], \
        "the new Eye holds no old network - only its mark and the names not to teach on arrays"
    assert json.loads((home / "set_aside_parts.json").read_text())["parts"] == {"pictures": {"why": "arrays"}}
    assert not (tmp_path / "models" / "pairs" / "blocks_walked.json").exists()
    assert json.loads((kept / "blocks_walked_of_the_old_eye.json").read_text()) == {"text": 9}
    written = (tmp_path / "control" / eye_reset.DONE).read_text().strip().splitlines()
    assert len(written) == 1 and json.loads(written[0])["kept_on"] == ["set_aside_parts.json"]


def test_it_is_done_once_for_each_request(tmp_path):
    """Intention: the request is taken away, so the next start does not move the new Eye aside too."""
    _old_eye(tmp_path)
    (tmp_path / "control" / eye_reset.REQUEST).write_text("{}")
    assert eye_reset.take(tmp_path) is not None
    assert not (tmp_path / "control" / eye_reset.REQUEST).exists()
    assert list((tmp_path / "control").glob("eye_reset.*.taken"))
    (tmp_path / "models" / "eye" / "new_network.bin").write_bytes(b"taught on the dehydrated form")
    assert eye_reset.take(tmp_path) is None
    assert (tmp_path / "models" / "eye" / "new_network.bin").is_file()


def test_an_eye_never_made_is_started_and_a_request_that_cannot_be_read_is_still_a_request(tmp_path):
    """Intention: nothing to move is not a failure; and the asking is the file, whatever is written in it."""
    (tmp_path / "control").mkdir(parents=True)
    (tmp_path / "control" / eye_reset.REQUEST).write_text("not json")
    done = eye_reset.take(tmp_path)
    assert done["old_eye_kept_at"] == "" and (tmp_path / "models" / "eye").is_dir()
