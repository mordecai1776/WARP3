# WARP3/warp2/control/tests/test_a_leftover_reload_flag_is_filed_before_removal.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_leftover_reload_flag_is_filed_before_removal.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/restart.py with the pretend Windows of
#              test_restart.py (no process is touched).
#  Description:
#    A leftover reload.flag is filed - its text, when it was written (UTC)
#    and whether this restart wrote it - before the restart removes it
#    (BUILD_LOG 2903).
#  User intention (Andrew, 2026-10-16): keep the warp running and
#    recoverable on its own. Found 2026-12-12 (Codex 894 via Muse 3651): the
#    17:08Z restart said only "leftover_reload_flag_removed", so whether a
#    self-reload had gone unacted could be told only from the source.
# ============================================================================
from __future__ import annotations

from warp2.control.restart import OWN_FLAG_TEXT, Restart
from warp2.control.tests.test_restart import Clock, Hands, _setup


def _removed(said):
    """Intention: the one note the restart made as it removed the flag."""
    found = [s for s in said["steps"] if s["step"] == "leftover_reload_flag_removed"]
    assert len(found) == 1
    return found[0]


def test_the_restarts_own_flag_is_filed_as_its_own(tmp_path, monkeypatch):
    """Intention: the flag step 3 wrote and the runner left is named as this restart's own, with its text and time."""
    state = _setup(tmp_path, monkeypatch)
    clock = Clock()
    hands = Hands(state, runner_quits_after=5.0, clock=clock)
    said = Restart(tmp_path, state, hands, clock=clock, sleep=clock.sleep).run({"why": "t", "grace_seconds": 60})
    note = _removed(said)
    assert note["ours"] is True
    assert note["said"] == OWN_FLAG_TEXT.decode().strip()
    assert note["written_utc"] and note["written_utc"].endswith("Z")


def test_a_flag_the_restart_did_not_write_is_filed_as_not_its_own(tmp_path, monkeypatch):
    """Intention: with no runner to ask, a flag already lying there is someone else's - filed with its own words."""
    state = _setup(tmp_path, monkeypatch)
    clock = Clock()
    hands = Hands(state, runner_quits_after=0.0, clock=clock)
    hands.live.pop(11, None)
    restart = Restart(tmp_path, state, hands, clock=clock, sleep=clock.sleep)
    restart.files.reload_flag.parent.mkdir(parents=True, exist_ok=True)
    restart.files.reload_flag.write_bytes(b"source changed: warp2/x.py\n")
    said = restart.run({"why": "t", "grace_seconds": 60})
    note = _removed(said)
    assert note["ours"] is False
    assert note["said"] == "source changed: warp2/x.py"
    assert not restart.files.reload_flag.exists()
