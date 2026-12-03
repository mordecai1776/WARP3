# WARP3/warp2/work/tests/test_a_session_ended_by_os_error_keeps_the_host.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_a_session_ended_by_os_error_keeps_the_host.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/session.py, warp2/work/host_at_end.py, warp2/work/loop.py.
#  Description:
#    A sitting that ends on an OSError (the 2026-11-22 10:03 UTC WinError 1450)
#    writes what the host looked like into its seal: free RAM, free commit,
#    open handles. Any other ending writes no such reading.
#  User intention: Andrew's standing grant (2026-10-16); asked by Codex-554 via
#    Muse-2156: "build the end-of-session snapshot first."
# ============================================================================
from __future__ import annotations

import pytest

from warp2.work.loop import Loop
from warp2.work.session import Session


def _machine(tmp_path):
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n", encoding="utf-8")
    return Loop(root, tmp_path / "state", run_id="host_at_end")


def test_a_sitting_ended_by_an_os_error_keeps_the_host_in_its_seal(tmp_path):
    """Intention: the seal of a sitting that died on an OSError says the host's RAM, commit and handles."""
    machine = _machine(tmp_path)
    with pytest.raises(OSError):
        with Session(machine, role="run"):
            raise OSError(1450, "Insufficient system resources exist to complete the requested service")
    last = machine.pathway.entries()[-1]
    assert last["verb"] == "seal_session"
    host = last.get("host_at_end")
    assert isinstance(host, dict)
    assert set(host) >= {"free_ram_mb", "free_commit_mb", "handles", "pid"}
    assert host["handles"] is None or host["handles"] > 0


def test_any_other_ending_keeps_no_host_reading(tmp_path):
    """Intention: only an operating system error asks for the reading; a plain crash or a clean end does not."""
    machine = _machine(tmp_path)
    with pytest.raises(RuntimeError):
        with Session(machine, role="run"):
            raise RuntimeError("not the host")
    assert "host_at_end" not in machine.pathway.entries()[-1]
    other = _machine(tmp_path / "b")
    with Session(other, role="run"):
        pass
    assert "host_at_end" not in other.pathway.entries()[-1]


def test_the_reading_never_raises_when_a_part_cannot_be_read():
    """Intention: a reading that fails is said as None, never an error at the end of a sitting."""
    from warp2.work.host_at_end import HostAtEnd

    def broken():
        raise RuntimeError("cannot read")
    assert HostAtEnd._mb(broken) is None
    assert HostAtEnd.wanted(OSError) and HostAtEnd.wanted(PermissionError) and not HostAtEnd.wanted(RuntimeError)
    assert not HostAtEnd.wanted(None)


def test_the_reading_says_commit_limit_used_and_its_lag(tmp_path):
    """Intention (BUILD_LOG 2175, Codex-555 via Muse-2158): commit limit and committed bytes, and the lag, are in the seal."""
    machine = _machine(tmp_path)
    with pytest.raises(OSError):
        with Session(machine, role="run"):
            raise OSError(1450, "Insufficient system resources exist to complete the requested service")
    host = machine.pathway.entries()[-1]["host_at_end"]
    assert set(host) >= {"commit_limit_mb", "committed_mb", "read_at", "lag_s", "lag_from"}
    assert isinstance(host["lag_s"], float) and 0.0 <= host["lag_s"] < 60.0
    assert host["read_at"] > 0
    if host["commit_limit_mb"] is not None and host["free_commit_mb"] is not None:
        assert host["committed_mb"] == host["commit_limit_mb"] - host["free_commit_mb"]
