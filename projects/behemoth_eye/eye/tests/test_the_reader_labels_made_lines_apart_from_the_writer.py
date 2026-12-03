# Pathway: projects/behemoth_eye/eye/tests/test_the_reader_labels_made_lines_apart_from_the_writer.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: eye/made_line_reader.py (MadeLineReader, label); hashlib, json, pathlib.
# Description: BUILD_LOG 2233 (Grok 757/758 via Muse 2341/2344). The made lines of save_keys.jsonl are checked by a
#   named reader, not by hand: hash of the raw line (with and without the Windows CR), the gap since the last made
#   line with any break in the key chain, and a label worked out again from edge_set before/after - growth and
#   rewiring (same count, new digest) told apart. Fails on the old code: there was no made_line_reader module.
# User intention: Andrew, 2026-10-25: say what you SEE vs what was inferred.
import hashlib
import json
from pathlib import Path

from projects.behemoth_eye.eye.made_line_reader import MadeLineReader, label


def _line(prior, key, action, before=None, after=None, moved=None, inputs=None, part="concept_web"):
    """Intention: one receipt line as the writer shapes it."""
    out = {"part": part, "prior_key": prior, "key": key, "action": action}
    if inputs is not None:
        out["inputs_moved"] = inputs
    if after is not None:
        out["edge_set"] = {"before": before, "after": after, "moved": moved}
    return out


def _write(tmp_path: Path, lines) -> Path:
    """Intention: the lines written with CRLF, as the warp writes them on Windows."""
    path = tmp_path / "save_keys.jsonl"
    path.write_bytes(b"".join(json.dumps(x).encode() + b"\r\n" for x in lines))
    return path


def test_growth_and_rewiring_get_different_labels():
    """Intention: Grok 758 - same count with a new digest is rewired, not the same label as growth."""
    assert label(_line("a", "b", "made", "10:aa", "12:bb", True)) == "real-grew"
    assert label(_line("a", "b", "made", "10:aa", "10:bb", True)) == "real-rewired"
    assert label(_line("a", "b", "made", "10:aa", "9:bb", True)) == "real-shrank"


def test_harmless_suspect_and_unread():
    """Intention: same edges are harmless; with a concepts.* input moved, harmless-suspect; no before, unread."""
    assert label(_line("a", "b", "made", "10:aa", "10:aa", False, {"counts": [1, 2]})) == "harmless"
    assert label(_line("a", "b", "made", "10:aa", "10:aa", False, {"concepts.broader": [1, 2]})) == "harmless-suspect"
    assert label(_line("a", "b", "made", None, "10:aa", None)) == "unread"
    assert label(_line("a", "a", "kept")) == "kept"


def test_the_reader_hashes_lists_the_gap_and_finds_a_break(tmp_path):
    """Intention: each made line carries both hashes, the kept lines since the last make, and a key-chain break."""
    lines = [_line(None, "k1", "made", None, "10:aa"),
             _line("k1", "k1", "kept"), _line("h", "h", "kept", part="hierarchy:concepts"),
             _line("k1", "k1", "kept"),
             _line("k1", "k2", "made", "10:aa", "10:bb", False),   # writer says not moved: reader disagrees
             _line("kX", "kX", "kept"),                            # prior_key is not k2: a break
             _line("kX", "k3", "made", "10:bb", "11:cc", True)]
    path = _write(tmp_path, lines)
    found = MadeLineReader(path).read()
    assert [f["line"] for f in found] == [1, 5, 7]
    second = found[1]
    assert second["label"] == "real-rewired" and second["writer_agrees"] is False
    assert [g["line"] for g in second["gap"]] == [2, 4]
    raw = path.read_bytes().split(b"\n")[4]
    assert second["sha256_16_cr"] == hashlib.sha256(raw).hexdigest()[:16]
    assert second["sha256_16"] == hashlib.sha256(raw.rstrip(b"\r")).hexdigest()[:16]
    third = found[2]
    assert third["gap"] == [{"line": 6, "action": "kept", "break": True}]
    assert MadeLineReader(path).tally(5) == {"real-rewired": 1, "real-grew": 1}


def test_each_made_line_gives_its_save_time_read_time_and_gap(tmp_path):
    """Intention (BUILD_LOG 2236, Grok 760 via Muse 2349): the reader names when the line was saved, when it read it,
    and the seconds between - the unlabelled window measured. A line with no save time gives None, not a guess.
    Fails on the old code: no read_at / gap_seconds in a record."""
    from datetime import datetime, timedelta, timezone
    saved = datetime.now(timezone.utc) - timedelta(seconds=600)
    first = _line(None, "k1", "made", "10:aa", "10:bb", True)
    first["at"] = saved.isoformat()
    path = _write(tmp_path, [first, _line("k1", "k2", "made", "10:bb", "11:cc", True)])
    found = MadeLineReader(path).read()
    read_at = datetime.fromisoformat(found[0]["read_at"])
    assert found[0]["gap_seconds"] == round((read_at - saved).total_seconds(), 3)
    assert 599 < found[0]["gap_seconds"] < 700
    assert found[1]["gap_seconds"] is None and found[1]["read_at"] == found[0]["read_at"]
