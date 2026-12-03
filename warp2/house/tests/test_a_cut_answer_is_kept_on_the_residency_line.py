# WARP3/warp2/house/tests/test_a_cut_answer_is_kept_on_the_residency_line.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_cut_answer_is_kept_on_the_residency_line.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{server,residency}.py.
#  Description:
#    A chat answer the house stopped at the asker's wait (BUILD_LOG 2178)
#    says `cut` to the asker; its residency line must say `cut` too, so a
#    clean cut can be seen from the house's own record. An answer that was
#    not cut carries no `cut` mark. (Fails on the old server/residency,
#    which kept no `cut` on the line.)
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    (Muse-2178: "the residency line keeps no `cut` mark, so a clean cut is
#    still not seen from the record alone". BUILD_LOG 2180.)
# ============================================================================
from __future__ import annotations

import json
import threading
import urllib.request

from warp2.house import server
from warp2.house.residency import Residency


class _Asks:
    """A stop raised after `n` POSTs have been answered."""

    def __init__(self, n):
        self.n, self.done = n, 0

    def raised(self):
        return self.done >= self.n


class _House:
    """Intention: a house whose answer is cut when the asker gave a wait, and whole when not."""

    def __init__(self, stop):
        self.stop = stop

    def chat(self, name, prompt, tokens, wait=0.0):
        self.stop.done += 1
        return {"model": name, "content": "part", "where": "cpu", "cut": bool(wait)}

    def ps(self):
        return {"models": []}

    def give_back(self):
        return []

    def put_down(self, name=""):
        return {"put_down": []}


class _Board:
    def register(self, name): pass
    def unregister(self): pass


class _Unfenced:
    def again(self): pass


def _post(port, body):
    """Intention: one chat ask; its JSON answer."""
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(request, timeout=10).read())


def test_a_cut_answer_says_cut_on_its_residency_line(tmp_path):
    """Intention: an ask with a wait (cut) and one without -> the first line says cut, the second has no mark."""
    stop = _Asks(2)
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: 1795046400.0)
    serving = threading.Thread(target=server.serve, args=(tmp_path, tmp_path, _House(stop), stop, _Board(),
                                                          _Unfenced(), kept), daemon=True)
    serving.start()
    address = server.address_file(tmp_path)
    for _ in range(200):
        if address.exists():
            break
        threading.Event().wait(0.05)
    port = json.loads(address.read_text())["port"]
    assert _post(port, {"model": "m", "prompt": "hi", "wait": 5})["cut"] is True
    assert _post(port, {"model": "m", "prompt": "hi"})["cut"] is False
    serving.join(timeout=30)
    lines = [json.loads(x) for x in kept.file_for(1795046400.0).read_text().splitlines()]
    assert lines[0].get("cut") is True
    assert "cut" not in lines[1]
    print("\n  [OK] a cut answer is marked cut on the house's own line; a whole one is not")


def test_note_keeps_cut_apart_from_asker_left(tmp_path):
    """Intention: `cut` and `asker_left` are two different marks; each is written only when true."""
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: 1795046400.0)
    assert kept.note("/api/chat", "m", 200, "cpu", [], cut=True) is True
    assert kept.note("/api/chat", "m", 200, "cpu", [], asker_left=True) is True
    lines = [json.loads(x) for x in kept.file_for(1795046400.0).read_text().splitlines()]
    assert lines[0].get("cut") is True and "asker_left" not in lines[0]
    assert lines[1].get("asker_left") is True and "cut" not in lines[1]
    print("\n  [OK] cut and asker_left are kept apart")
