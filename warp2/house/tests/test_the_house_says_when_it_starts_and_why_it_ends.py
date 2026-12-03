# WARP3/warp2/house/tests/test_the_house_says_when_it_starts_and_why_it_ends.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_the_house_says_when_it_starts_and_why_it_ends.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/server.py (serve, Lifecycle, address_file).
#  Description:
#    The house writes a start line (its pid, port and code mark) and an end
#    line saying why it ended: ALL_STOP, or its code written again. Fails on
#    the old code: it said nothing on start, nor on ending for new code or
#    ALL_STOP (BUILD_LOG 2445; Codex 708 asked for that record).
#  User intention (Andrew, 2026-10-16): get everything in working order.
# ============================================================================
"""Tests that the house says when it starts and why it ends."""
from __future__ import annotations

import os
import threading
import time

from warp2.house import server


class _House:
    def ps(self):
        return {"models": []}

    def give_back(self):
        pass

    def put_down(self, name=""):
        return {}


class _Stop:
    def __init__(self):
        self.up = False

    def raised(self):
        return self.up


class _Board:
    def register(self, name): pass

    def unregister(self): pass


class _Unfenced:
    def again(self): pass


def _run(tmp_path, monkeypatch, end):
    """Intention: a house served in a thread, ended by `end(root, stop)`; what it printed."""
    root = tmp_path / "root"
    code = root / "warp2" / "house" / "x.py"
    code.parent.mkdir(parents=True)
    code.write_text("x = 1\n")
    os.utime(code, (1000000000, 1000000000))
    state = tmp_path / "state"
    (state / "house").mkdir(parents=True)
    lines = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: lines.append(" ".join(str(x) for x in a)))
    from warp2.record import heartbeat
    monkeypatch.setattr(heartbeat, "BEAT_SECONDS", 0.1)
    stop = _Stop()
    run = threading.Thread(target=server.serve, daemon=True,
                           kwargs=dict(root=root, state=state, house=_House(), stop=stop, board=_Board(),
                                       fenced=_Unfenced(), residency=None))
    run.start()
    for _ in range(200):
        if server.address_file(state).exists() and lines:
            break
        time.sleep(0.02)
    end(code, stop)
    run.join(10.0)
    assert not run.is_alive()
    return lines


def test_the_house_says_it_starts_and_that_all_stop_ended_it(tmp_path, monkeypatch):
    """Intention: a start line with the pid and port; an end line naming ALL_STOP."""
    def end(code, stop):
        stop.up = True
    lines = _run(tmp_path, monkeypatch, end)
    assert any(f"house {os.getpid()} starts: listening on 127.0.0.1:" in l for l in lines)
    assert any("ends: ALL_STOP was raised" in l for l in lines)


def test_the_house_says_new_code_ended_it(tmp_path, monkeypatch):
    """Intention: its code written again -> an end line that says so."""
    def end(code, stop):
        os.utime(code, (1000000100, 1000000100))
    lines = _run(tmp_path, monkeypatch, end)
    assert any("ends: its code was written again" in l for l in lines)


def test_a_lifecycle_line_names_the_time_pid_and_words(capsys):
    """Intention: each line is stamped with the time and this process's id."""
    server.Lifecycle(0.0).ending("because")
    out = capsys.readouterr().out
    assert f"house {os.getpid()} ends: because" in out and out[:4].isdigit()
