# WARP2/warp2/record/tests/test_quiet.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_quiet.py
#  Used by   : pytest.
#  Uses      : warp2/record/quiet.py, warp2/record/children.py.
#  Description:
#    A background program is started with no window on Windows (and nothing
#    changes elsewhere); a watched child keeps its own group and gets no window.
#  User intention (Andrew, 2026-10-08): "a bunch of terminals were being opened
#    up and closing and ruining the user experience".
# ============================================================================
from __future__ import annotations

import warp2.record.children as children
import warp2.record.quiet as quiet_mod


def test_no_window_on_windows_and_nothing_elsewhere(monkeypatch):
    """Intention: the flag only where it means something."""
    monkeypatch.setattr(quiet_mod, "NO_WINDOW", 0)
    assert quiet_mod.quiet() == {} and quiet_mod.flags(4) == 4
    monkeypatch.setattr(quiet_mod, "NO_WINDOW", 0x08000000)
    assert quiet_mod.quiet() == {"creationflags": 0x08000000}
    assert quiet_mod.flags(0x200) == 0x08000200


def test_a_watched_child_gets_its_group_and_no_window(monkeypatch):
    """Intention: the group (so it can be killed whole) and no console window."""
    monkeypatch.setattr(children, "WINDOWS", True)
    monkeypatch.setattr(quiet_mod, "NO_WINDOW", 0x08000000)
    monkeypatch.setattr(children.subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200, raising=False)
    assert children._own_group() == {"creationflags": 0x08000200}


def test_every_background_start_in_the_record_is_quiet():
    """Intention: the calls that flashed windows on 2026-10-08 all ask for none."""
    from pathlib import Path
    root = Path(children.__file__).resolve().parents[2]
    for name in ("warp2/record/stamp.py", "warp2/record/processes.py", "warp2/record/writes.py",
                 "warp2/work/web_lane.py", "warp2/gate/slop_detector.py"):
        text = (root / name).read_text(encoding="utf-8")
        assert "**quiet()" in text, name
