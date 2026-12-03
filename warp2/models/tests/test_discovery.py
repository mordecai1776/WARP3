# WARP3/warp2/models/tests/test_discovery.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_discovery.py
#  Used by   : pytest.
#  Uses      : warp2/models/{backends,roster}.py; stdlib http.server.
#  Description:
#    Finding what a machine has, tested against a real server that answers on a
#    real port — because a discovery tested only against a fake would prove
#    nothing about whether it can talk to anything.
#  User intention (Andrew):
#    The models are on his machine. He should not have to know which port his
#    runner chose in order to use it.
# ============================================================================
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from warp2.models.backends import discover
from warp2.models.roster import ROSTER, find, read


class _Runner(BaseHTTPRequestHandler):
    ANSWER = {"data": [{"id": "qwen2.5-coder-7b"}, {"id": "granite-4.1-3b"}]}

    def do_GET(self):
        body = json.dumps(self.ANSWER).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        return


def _serving():
    server = HTTPServer(("127.0.0.1", 0), _Runner)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}/v1"


def test_a_runner_that_is_there_is_found(tmp_path):
    server, base = _serving()
    try:
        found = discover([base])
        assert [entry["name"] for entry in found] == ["qwen2.5-coder-7b", "granite-4.1-3b"]
        assert found[0]["url"].endswith("/v1/chat/completions")
    finally:
        server.shutdown()


def test_an_address_with_nothing_on_it_is_not_an_error():
    """Intention: not being there is the ordinary case on a machine running one
    runner out of four. Four addresses are asked and three of them say
    nothing, every time."""
    assert discover(["http://127.0.0.1:1/v1"], timeout=1.0) == []


def test_finding_writes_nothing_until_told_to(tmp_path):
    """Intention: the same rule as proposing areas. What is on this machine is
    a fact; which of them should be doing the work is a decision."""
    server, base = _serving()
    root = tmp_path / "tree"
    root.mkdir()
    try:
        report = find(root, bases=[base])
        assert len(report["found"]) == 2
        assert report["written"] == ""
        assert not (root / ROSTER).exists()

        written = find(root, bases=[base], write=True)
        assert written["written"].endswith(ROSTER)
        names = [entry["name"] for entry in read(root)]
        assert names == ["qwen2.5-coder-7b", "granite-4.1-3b"]
        assert read(root)[0]["kinds"] == ["build", "test", "revise", "connect"]
    finally:
        server.shutdown()


def test_writing_twice_does_not_double_the_roster(tmp_path):
    # Intention: a person will run it twice. A roster with a model in it twice
    # would give that model two entries in the fleet and two scoreboards.
    server, base = _serving()
    root = tmp_path / "tree"
    root.mkdir()
    try:
        find(root, bases=[base], write=True)
        find(root, bases=[base], write=True)
        assert len(read(root)) == 2
    finally:
        server.shutdown()


def test_a_runner_that_names_its_models_differently_is_still_read():
    """Intention: runners disagree about whether the list is under "data" or
    "models", and about whether an entry is a string or an object with an id.
    One reader that looks in the known places beats a parser per runner."""
    from warp2.models.backends import _model_names
    assert _model_names({"data": [{"id": "a"}]}) == ["a"]
    assert _model_names({"models": [{"name": "b"}]}) == ["b"]
    assert _model_names(["c"]) == ["c"]
    assert _model_names({"nothing": 1}) == []
