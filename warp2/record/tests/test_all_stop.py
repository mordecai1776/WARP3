# WARP2/warp2/record/tests/test_all_stop.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_all_stop.py
#  Used by   : pytest.
#  Uses      : warp2/record/all_stop.py, warp2/record/stop.py.
#  Description:
#    A window's Stop raises the flag first and then ends every process this
#    system owns, the way ALL_STOP.bat does.
#  User intention (Andrew): "Stop is a kill switch, never a cooperative flag"
#    (check F3, 2026-10-09).
# ============================================================================
from __future__ import annotations

from warp2.record import all_stop
from warp2.record.stop import Halt


def test_a_window_stop_raises_the_flag_then_ends_the_work(tmp_path, monkeypatch):
    order = []
    monkeypatch.setattr(all_stop, "end_the_work",
                        lambda: order.append(("ended", Halt(tmp_path).raised())) or [])
    record = all_stop.halt(tmp_path, "pressed stop", beside=False)
    assert Halt(tmp_path).raised()
    assert order == [("ended", True)]
    assert record["ended"] == []
    Halt(tmp_path).clear()


def test_the_window_buttons_use_the_kill_not_only_the_flag():
    from pathlib import Path
    root = Path(__file__).resolve().parents[3]
    for rel in ("warp2/app/pages/home.py", "warp2/ui/observer.py", "warp2/ask/window.py"):
        text = (root / rel).read_text(encoding="utf-8")
        assert "warp2.record.all_stop" in text, rel
        assert ".raise_stop(" not in text, rel
