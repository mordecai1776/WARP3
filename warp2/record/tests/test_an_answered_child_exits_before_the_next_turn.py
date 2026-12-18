# WARP3/warp2/record/tests/test_an_answered_child_exits_before_the_next_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_an_answered_child_exits_before_the_next_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : Supervisor._watch with deterministic process/queue stand-ins.
#  Description:
#    receiving a result is not proof the child has released its memory.
#  User intention: no overlapping finished children; codex-482.
# ============================================================================
from types import SimpleNamespace
import time
from warp2.record.tests.test_supervisor import _supervisor


class Leaving:
    pid = 123
    exitcode = 0

    def __init__(self):
        self.joins = 0
        self.alive = True

    def is_alive(self):
        return self.alive

    def join(self, timeout):
        self.joins += 1
        if self.joins == 2:
            self.alive = False


def _result():
    return SimpleNamespace(empty=lambda: False, get=lambda: ("ok", {"saved": True}, {}))


def test_an_answered_child_is_gone_before_the_supervisor_returns(tmp_path, monkeypatch):
    sup, _, _ = _supervisor(tmp_path, monkeypatch)
    proc = Leaving()
    looks = []
    watching = SimpleNamespace(forget=lambda: None)
    fenced = SimpleNamespace(look=lambda: looks.append(proc.alive))
    answer = sup._watch("done", proc, _result(), watching, None, time.monotonic(), fenced)
    assert answer["outcome"] == "ok" and answer["value"] == {"saved": True}
    assert not proc.is_alive(), "a result must not release the next turn while the child still owns memory"
    assert len(looks) >= 2


def test_stop_is_honored_while_an_answered_child_is_exiting(tmp_path, monkeypatch):
    sup, _, _ = _supervisor(tmp_path, monkeypatch)
    proc = Leaving()
    ended = []
    monkeypatch.setattr(sup.stop, "raised", lambda: True)
    def end(child):
        ended.append(child.pid)
        child.alive = False
    monkeypatch.setattr(sup, "_end", end)
    sup._watch("done", proc, _result(), SimpleNamespace(forget=lambda: None),
               None, time.monotonic(), SimpleNamespace(look=lambda: None))
    assert ended == [proc.pid]
    assert not proc.is_alive()
