# WARP3/projects/behemoth_eye/eye/tests/test_a_held_move_is_written_down.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_held_move_is_written_down.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/keeping.py (replace_patiently, note_hold, HOLD_LOG).
#  Description:
#    Every pair-file move that a hold refused at least once is written down in
#    state/diagnostics/held_moves.jsonl: which file, how many refusals, how many
#    seconds it waited, and whether it went through or gave up. BUILD_LOG 1374
#    waits about 25 s; nobody had measured how long holds last (Muse-1388), so
#    whether 25 s is enough was a guess. Now it is measured (BUILD_LOG 1378).
#  User intention (Andrew, 2026-10-25): concept pairs are "SAVED AND RETRAINED, not thrown away".
# ============================================================================
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


class _Hold:
    """Intention: os.replace refused `times` times, as a Windows hold refuses it, then the real move."""

    def __init__(self, times: int) -> None:
        """Intention: how many refusals before the hold passes."""
        self.times, self.calls, self.real = times, 0, os.replace

    def __call__(self, src, dst):
        """Intention: refuse while held, then move for real."""
        self.calls += 1
        if self.calls <= self.times:
            raise PermissionError(13, "Access is denied")
        return self.real(src, dst)


def _lines(path: Path) -> list:
    """Intention: the notes written, one dict per line; none when the file was never made."""
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_a_move_that_waited_is_written_down(tmp_path, monkeypatch):
    """Intention: two refusals then the move: one note naming the file, 2 refusals, outcome moved."""
    from projects.behemoth_eye.eye import keeping
    log = tmp_path / "held_moves.jsonl"
    monkeypatch.setitem(keeping.HOLD_LOG, "path", log)
    monkeypatch.setattr(keeping.os, "replace", _Hold(2))
    temporary, target = tmp_path / "a.pt.tmp", tmp_path / "a.pt"
    temporary.write_bytes(b"learned")
    keeping.replace_patiently(temporary, target, sleep=lambda s: None)
    notes = _lines(log)
    assert len(notes) == 1
    assert notes[0]["file"] == "a.pt" and notes[0]["refused"] == 2 and notes[0]["outcome"] == "moved"
    assert notes[0]["seconds"] >= 0


def test_a_hold_that_never_passes_is_written_down_before_it_is_raised(tmp_path, monkeypatch):
    """Intention: when the waits are spent the note says gave_up, and the refusal is still raised."""
    from projects.behemoth_eye.eye import keeping
    log = tmp_path / "held_moves.jsonl"
    monkeypatch.setitem(keeping.HOLD_LOG, "path", log)
    monkeypatch.setattr(keeping.os, "replace", _Hold(10 ** 6))
    temporary, target = tmp_path / "b.pt.tmp", tmp_path / "b.pt"
    temporary.write_bytes(b"learned")
    with pytest.raises(PermissionError):
        keeping.replace_patiently(temporary, target, waits=(0.0, 0.0), sleep=lambda s: None)
    notes = _lines(log)
    assert len(notes) == 1 and notes[0]["outcome"] == "gave_up" and notes[0]["refused"] == 2


def test_a_move_never_refused_writes_nothing(tmp_path, monkeypatch):
    """Intention: ordinary saves leave no note, so the file holds only real holds."""
    from projects.behemoth_eye.eye import keeping
    log = tmp_path / "held_moves.jsonl"
    monkeypatch.setitem(keeping.HOLD_LOG, "path", log)
    temporary, target = tmp_path / "c.pt.tmp", tmp_path / "c.pt"
    temporary.write_bytes(b"learned")
    assert keeping.replace_patiently(temporary, target, sleep=lambda s: None) == 0
    assert _lines(log) == []


def test_a_note_that_cannot_be_written_does_not_stop_the_save(tmp_path, monkeypatch):
    """Intention: the note is about the save; a note folder that cannot be made must not fail the move."""
    from projects.behemoth_eye.eye import keeping
    blocker = tmp_path / "not_a_folder"
    blocker.write_text("x")
    monkeypatch.setitem(keeping.HOLD_LOG, "path", blocker / "held_moves.jsonl")
    monkeypatch.setattr(keeping.os, "replace", _Hold(1))
    temporary, target = tmp_path / "d.pt.tmp", tmp_path / "d.pt"
    temporary.write_bytes(b"learned")
    keeping.replace_patiently(temporary, target, sleep=lambda s: None)
    assert target.read_bytes() == b"learned"
