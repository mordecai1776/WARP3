# WARP3/warp2/house/tests/test_a_failed_house_ask_keeps_its_stack.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_failed_house_ask_keeps_its_stack.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{server,residency}.py.
#  Description:
#    A failed house ask keeps its WHOLE stack on the house's own residency
#    line ("stack"), not only its last line ("why"), so the place that failed
#    can be found from the house's record afterwards. A good ask has none.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    (Two qwen2.5-coder 500s on 2026-12-01 01:48Z, "Tensor on device cpu is
#    not on the expected device meta", kept only that line; the stack went
#    only to the asker and was found nowhere. Codex 724, BUILD_LOG 2476.)
# ============================================================================
from __future__ import annotations

import io
import json

from warp2.house import server
from warp2.house.residency import Residency


class _House:
    """Answers "known"; fails any other model from inside a named loader function."""

    def chat(self, name, prompt, tokens):
        """Intention: a failure raised one call deep, so its stack names that call."""
        if name != "known":
            _load_adapter_onto_meta()
        return {"model": name, "content": "hi", "where": "cpu"}

    def ps(self):
        """Intention: nothing held."""
        return {"models": []}


def _load_adapter_onto_meta():
    """Intention: stands for the loader whose tensor is on the wrong device."""
    raise RuntimeError("Tensor on device cpu is not on the expected device meta!")


class _Unfenced:
    """Intention: no fence in a test."""

    def again(self):
        """Intention: nothing to measure."""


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
    """Intention: the day's residency lines."""
    return [json.loads(x) for x in kept.file_for(1795046400.0).read_text().splitlines()]


def test_a_failed_ask_keeps_its_whole_stack(tmp_path):
    """Intention: a 500's line keeps the stack, naming the function that raised, beside its one-line why."""
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: 1795046400.0)
    _ask(server._handler(_House(), _Unfenced(), kept), {"model": "coder", "prompt": "x"})
    line = _lines(kept)[0]
    assert line["status"] == 500
    assert line["why"] == "RuntimeError: Tensor on device cpu is not on the expected device meta!"
    assert "Traceback" in line["stack"] and "_load_adapter_onto_meta" in line["stack"]
    print("\n  [OK] a failed ask keeps its whole stack:", line["stack"].splitlines()[-2].strip())


def test_a_good_ask_has_no_stack(tmp_path):
    """Intention: an answered ask's line carries no stack."""
    kept = Residency(tmp_path, own=lambda: 0, clock=lambda: 1795046400.0)
    _ask(server._handler(_House(), _Unfenced(), kept), {"model": "known", "prompt": "x"})
    line = _lines(kept)[0]
    assert line["status"] == 200 and "stack" not in line
    print("\n  [OK] a good ask: no stack")
