# WARP2/warp2/record/tests/test_stop.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_stop.py
#  Used by   : pytest.
#  Uses      : warp2/record/stop.py.
#  Description:
#    Holds the stop to the three things that make it a kill switch: it lives
#    outside the tree, a person can see and drop it, and lifting it is explicit.
#  User intention (Andrew):
#    "I never ran or hit an all stop" — and he had not; WARP's own test suite
#    had, three times, because the runtime home was resolved from somewhere a
#    test could not redirect. The first test here is that lesson.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.record import stop


def test_the_runtime_home_is_redirectable_so_a_test_can_never_halt_the_real_warp(tmp_path, monkeypatch):
    monkeypatch.setenv(stop.RUNTIME_ENV, str(tmp_path / "runtime"))
    assert stop.runtime_dir() == tmp_path / "runtime"
    switch = stop.Stop()
    switch.raise_stop("from a test")
    assert switch.path.is_relative_to(tmp_path)


def test_the_runtime_home_is_never_the_workspace(tmp_path, monkeypatch):
    monkeypatch.delenv(stop.RUNTIME_ENV, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData"))
    home = stop.runtime_dir()
    assert "AppData" in str(home)


def test_a_raised_stop_is_visible_beside_the_workspace_too(tmp_path, monkeypatch):
    monkeypatch.setenv(stop.RUNTIME_ENV, str(tmp_path / "runtime"))
    mirror = tmp_path / "state" / "locks" / "stop.flag"
    switch = stop.Stop(mirror=mirror)
    switch.raise_stop("manual ALL_STOP", by="andrew")
    # Intention: a person must be able to see a halt without a tool, and drop it
    # with a mouse.
    assert mirror.exists()
    assert switch.record()["by"] == "andrew"


def test_the_mirror_alone_still_halts(tmp_path, monkeypatch):
    monkeypatch.setenv(stop.RUNTIME_ENV, str(tmp_path / "runtime"))
    mirror = tmp_path / "stop.flag"
    mirror.parent.mkdir(parents=True, exist_ok=True)
    mirror.write_text('{"reason": "dropped by hand"}', encoding="utf-8")
    assert stop.Stop(mirror=mirror).raised() is True


def test_clearing_is_explicit_and_attributed(tmp_path, monkeypatch):
    monkeypatch.setenv(stop.RUNTIME_ENV, str(tmp_path / "runtime"))
    mirror = tmp_path / "stop.flag"
    switch = stop.Stop(mirror=mirror)
    switch.raise_stop("halted for a reason")
    cleared = switch.clear(by="andrew")
    assert switch.raised() is False
    assert cleared["cleared"]["reason"] == "halted for a reason"
    assert cleared["by"] == "andrew"


def test_an_unreadable_flag_still_counts_as_stopped(tmp_path, monkeypatch):
    # Intention: a corrupted stop flag must fail SAFE. Treating an unparseable
    # halt as "not halted" is the one interpretation that can never be allowed.
    monkeypatch.setenv(stop.RUNTIME_ENV, str(tmp_path / "runtime"))
    switch = stop.Stop()
    switch.raise_stop("real")
    Path(switch.path).write_text("{ this is not json", encoding="utf-8")
    assert switch.raised() is True
    assert "unreadable" in switch.record()["reason"]
