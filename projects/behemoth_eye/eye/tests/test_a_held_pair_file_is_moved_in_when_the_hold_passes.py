# WARP3/projects/behemoth_eye/eye/tests/test_a_held_pair_file_is_moved_in_when_the_hold_passes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_held_pair_file_is_moved_in_when_the_hold_passes.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/keeping.py (replace_patiently, REPLACE_REFUSED), eye/warp_eye.py (_atomic).
#  Description:
#    A finished pair file is moved into place even when another process holds the target for a moment. Measured
#    2026-11-07 16:54 UTC: try_eye_on_tasks lost 865 s of Eye work when the move of pairs/5c87...pt was refused
#    (WinError 5) while OneDrive held the file to sync it. The move now waits and tries again (BUILD_LOG 1374);
#    a hold that never passes is still raised, so nothing is hidden.
#  User intention (Andrew, 2026-10-25): concept pairs are "SAVED AND RETRAINED, not thrown away".
# ============================================================================
from __future__ import annotations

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


def test_a_move_refused_twice_goes_through_when_the_hold_passes(tmp_path, monkeypatch):
    """Intention: two refusals, then the file is in place with its bytes, and the refusals are counted."""
    from projects.behemoth_eye.eye import keeping
    hold = _Hold(2)
    monkeypatch.setattr(keeping.os, "replace", hold)
    before = keeping.REPLACE_REFUSED["count"]
    temporary, target = tmp_path / "a.pt.tmp", tmp_path / "a.pt"
    temporary.write_bytes(b"learned")
    waited = []
    assert keeping.replace_patiently(temporary, target, sleep=waited.append) == 2
    assert target.read_bytes() == b"learned" and not temporary.exists()
    assert waited == list(keeping.REPLACE_WAITS[:2])
    assert keeping.REPLACE_REFUSED["count"] - before == 2


def test_a_hold_that_never_passes_is_still_raised(tmp_path, monkeypatch):
    """Intention: once the waits are spent the refusal is raised, and the finished file is kept under its temporary
    name."""
    from projects.behemoth_eye.eye import keeping
    monkeypatch.setattr(keeping.os, "replace", _Hold(10 ** 6))
    temporary, target = tmp_path / "b.pt.tmp", tmp_path / "b.pt"
    temporary.write_bytes(b"learned")
    with pytest.raises(PermissionError):
        keeping.replace_patiently(temporary, target, waits=(0.0, 0.0), sleep=lambda s: None)
    assert temporary.read_bytes() == b"learned" and not target.exists()


def test_the_eyes_own_files_wait_through_a_hold_too(tmp_path, monkeypatch):
    """Intention: warp_eye's whole-file write (eye.pt, pending.pt, ...) waits the same way. Fails on the old code,
    which called os.replace once and raised."""
    from projects.behemoth_eye.eye import warp_eye
    monkeypatch.setattr(warp_eye.os, "replace", _Hold(1))  # the same os module keeping uses
    target = tmp_path / "eye.pt"
    warp_eye._atomic(target, lambda p: p.write_bytes(b"eye"))
    assert target.read_bytes() == b"eye"


def test_every_pair_file_move_in_keeping_waits_through_a_hold():
    """Intention: no pair, master or layer file in keeping.py is moved into place by a bare os.replace any more
    (put_away, which already lets a stuck leftover stay, is the one move left as it was)."""
    from projects.behemoth_eye.eye import keeping
    text = Path(keeping.__file__).read_text(encoding="utf-8")
    assert text.count("os.replace(temporary, target)") == 1  # the one inside replace_patiently itself
    # Intention (2026-11-21: the Eye from its book alone): keeping.py writes no pair, master or layer file at all now -
    # each is kept only small (held_small/door.py keep_only) - so nothing in it is moved into place, and none is saved.
    assert text.count("replace_patiently(temporary, target)") == 0
    assert "torch.save(" not in text
