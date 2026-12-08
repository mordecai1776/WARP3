# WARP3/warp2/control/tests/test_a_settled_source_change_is_taken_up.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_settled_source_change_is_taken_up.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/settled_source.py, warp2/run.py (_Reload).
#  Description:
#    A source change that has been quiet 120 minutes is taken up at the
#    next pass end even if another file changed since the last pass (the old burst rule alone waited a pass more);
#    during a pass the card beat's look asks for the reload by writing the reload flag; a fresh change is still
#    left alone, and the look is spaced out. BUILD_LOG 2780.
#  User intention (Andrew, 2026-10-16): the warp reloads itself when its source changes.
# ============================================================================
from __future__ import annotations

import os
import time
from pathlib import Path

from warp2.control.settled_source import SettledSource


def _write(root: Path, name: str, text: str, age_seconds: float = 0.0) -> None:
    """Intention: one source file, written as if `age_seconds` ago."""
    path = root / "warp2" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    when = time.time() - age_seconds
    os.utime(path, (when, when))


def test_quiet_and_old_changes_count_as_settled_and_fresh_ones_do_not():
    """Intention: quiet and old changes count as settled and fresh ones do not."""
    now = 1_000_000.0
    loaded = (("a.py", int((now - 9 * 3600) * 1e9), 10),)
    rule = SettledSource()
    assert rule.why(loaded, loaded, now=now) == ""
    quiet = (("a.py", int((now - 3 * 3600) * 1e9), 11),)
    assert "quiet for 180 minutes" in rule.why(loaded, quiet, now=now)
    fresh = (("a.py", int((now - 60) * 1e9), 11),)
    assert rule.why(loaded, fresh, now=now) == ""
    assert "first seen 7.0 hours ago" in rule.why(loaded, quiet, first_seen=now - 7 * 3600, now=now)


def test_a_quiet_change_is_taken_at_the_first_pass_end(tmp_path, monkeypatch):
    """Intention: a quiet change is taken at the first pass end."""
    from warp2 import run
    root, state = tmp_path / "tree", tmp_path / "state"
    _write(root, "a.py", "x = 1\n", age_seconds=10 * 3600)
    watch = run._Reload(root, state)
    monkeypatch.setattr(watch.watcher, "hold_reload", lambda why: False)
    _write(root, "a.py", "x = 22\n", age_seconds=3 * 3600)
    assert watch.asked() == "the source changed" and watch.fired


def test_a_fresh_change_still_waits_a_pass(tmp_path, monkeypatch):
    """Intention: a fresh change still waits a pass."""
    from warp2 import run
    root, state = tmp_path / "tree", tmp_path / "state"
    _write(root, "a.py", "x = 1\n", age_seconds=10 * 3600)
    watch = run._Reload(root, state)
    monkeypatch.setattr(watch.watcher, "hold_reload", lambda why: False)
    _write(root, "a.py", "x = 22\n")
    assert watch.asked() == ""
    assert watch.look() == "" and not watch.flag.exists()


def test_during_a_pass_a_settled_change_writes_the_reload_flag_once(tmp_path):
    """Intention: during a pass a settled change writes the reload flag once."""
    from warp2 import run
    root, state = tmp_path / "tree", tmp_path / "state"
    _write(root, "a.py", "x = 1\n", age_seconds=10 * 3600)
    watch = run._Reload(root, state)
    _write(root, "a.py", "x = 22\n", age_seconds=3 * 3600)
    said = watch.look()
    assert "quiet" in said and watch.flag.read_text(encoding="utf-8").startswith("the source changed")
    watch.flag.unlink()
    assert watch.look() == "", "looks are spaced out"
    assert not watch.flag.exists()
