# WARP3/warp2/house/tests/test_a_failed_house_ask_keeps_its_reason.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_failed_house_ask_keeps_its_reason.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{server,residency}.py.
#  Description:
#    A failed house ask keeps its reason on the house's own residency line
#    ("why"), and an ask whose asker hung up before the answer could be sent
#    is marked "asker_left" - kept as it was answered, not turned into a 500.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    (Two 500s for granite-4.1-3b on 2026-11-20 08:02/08:03 UTC left no reason
#    anywhere; one more "500" at 08:10 was an answer whose asker had gone.
#    BUILD_LOG 2138.)
# ============================================================================
from __future__ import annotations

import io
import json

from warp2.house import server
from warp2.house.residency import Residency


class _House:
    """Answers "known"; fails any other model."""

    def chat(self, name, prompt, tokens):
        if name != "known":
            raise RuntimeError("could not load granite")
        return {"model": name, "content": "hi", "where": "cpu"}

    def ps(self):
        return {"models": []}


class _Unfenced:
    def again(self): pass


def _ask(handler_class, body):
    """Intention: run one POST through the handler with no socket - the ask is read from memory."""
    data = json.dumps(body).encode()
    handler = object.__new__(handler_class)
    handler.path, handler.headers = "/api/chat", {"Content-Length": str(len(data))}
    handler.rfile, handler.wfile = io.BytesIO(data), io.BytesIO()
    handler.request_version, handler.requestline, handler.command = "HTTP/1.1", "POST /api/chat HTTP/1.1", "POST"
    handler.client_address = ("127.0.0.1", 0)
    handler.do_POST()


def _lines(kept):
    return [json.loads(x) for x in kept.file_for(1795046400.0).read_text().splitlines()]


def test_a_failed_ask_keeps_its_reason_on_the_houses_line(tmp_path):
    """Intention: the model fails to load -> status 500 and why "RuntimeError: could not load granite"."""
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: 1795046400.0)
    _ask(server._handler(_House(), _Unfenced(), kept), {"model": "granite", "prompt": "x"})
    line = _lines(kept)[0]
    assert line["status"] == 500 and line["why"] == "RuntimeError: could not load granite"
    assert "asker_left" not in line
    print("\n  [OK] a failed ask keeps its reason:", line["why"])


def test_an_asker_that_hung_up_is_marked_not_made_a_500(tmp_path):
    """Intention: the answer is ready but the asker has gone -> status stays 200, asker_left, nothing raised."""
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: 1795046400.0)

    class _Gone(server._handler(_House(), _Unfenced(), kept)):
        def end_headers(self):
            raise ConnectionAbortedError(10053, "aborted by the software in your host machine")

    _ask(_Gone, {"model": "known", "prompt": "x"})
    line = _lines(kept)[0]
    assert line["status"] == 200 and line["asker_left"] is True and "why" not in line
    print("\n  [OK] an asker that hung up is marked asker_left; status kept 200")


def test_a_good_ask_has_neither_mark(tmp_path):
    """Intention: an answered ask's line carries no why and no asker_left."""
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: 1795046400.0)
    _ask(server._handler(_House(), _Unfenced(), kept), {"model": "known", "prompt": "x"})
    line = _lines(kept)[0]
    assert line["status"] == 200 and "why" not in line and "asker_left" not in line
    print("\n  [OK] a good ask: no why, no asker_left")


def test_a_long_reason_is_kept_whole():
    """Intention (BUILD_LOG 2139b): a reason longer than 600 characters is kept whole, not cut at a set length."""
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as folder:
        book = Residency(folder, own=lambda: 0, clock=lambda: 1795160000.0, pid=1)
        why = "RuntimeError: " + "x" * 1000
        assert book.note("/api/chat", "granite", 500, "card", [], why=why)
        line = json.loads(next(Path(folder, "house", "residency").glob("*.jsonl")).read_text(encoding="utf-8"))
        assert line["why"] == why
