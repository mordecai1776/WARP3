# WARP3/warp2/models/tests/test_patience.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_patience.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : warp2/models/patience.py, warp2/models/still_here.py,
#              warp2/models/backends.py (command_model), warp2/models/inference.py.
#  Description:
#    A model is never ended for being slow, only for going quiet; each time
#    it is ended the next wait doubles; the room that worked is kept; and the
#    Ollama child reads a streamed answer with its window from the roster.
#  User intention (Andrew):
#    2026-09-24: "there should not be a time out, just a check to make sure it
#    is still running", and "if everything fails it tries again with more and
#    more time until something does not fail."
# ============================================================================
import io
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest


def test_each_silence_doubles_the_room_and_an_answer_keeps_it(tmp_path):
    """Intention: more room after every miss; the room that worked stays."""
    from warp2.models.patience import Patience
    book = Patience(tmp_path / "patience.json")
    first = book.silence("m")
    book.went_silent("m")
    book.went_silent("m")
    assert book.silence("m") == first * 4
    book.answered("m")
    assert book.silence("m") == first * 4
    # Intention: kept across a restart.
    assert Patience(tmp_path / "patience.json").silence("m") == first * 4


def test_model_call_and_silence_budgets_cannot_grow_without_bound(tmp_path):
    from warp2.models.patience import MAX_CALL_SECONDS, MAX_SILENCE_SECONDS, Patience
    book = Patience(tmp_path / "patience.json")
    book._row("m")["whole"] = MAX_CALL_SECONDS * 100
    book._row("m")["silence"] = MAX_SILENCE_SECONDS * 100
    book._write()  # the book is read from disk on every ask (check G1)
    assert book.call_budget("m") == MAX_CALL_SECONDS
    assert book.silence_budget("m") == MAX_SILENCE_SECONDS
    whole = book.whole("m")
    book.ran_out("m")
    assert book.whole("m") == whole * 2


def test_still_here_beats_only_while_the_worker_is_there():
    """Intention: a dead server gets no beats, so the parent's silence check ends it."""
    import time
    from warp2.models.still_here import StillHere
    out = io.StringIO()
    beat = StillHere(0.05, alive=lambda: True, out=out).start()
    time.sleep(0.3)
    beat.stop()
    assert out.getvalue().count(".") >= 2
    quiet = io.StringIO()
    beat = StillHere(0.05, alive=lambda: False, out=quiet).start()
    time.sleep(0.3)
    beat.stop()
    assert quiet.getvalue() == ""


def test_a_slow_child_that_keeps_beating_is_not_ended(tmp_path):
    """THE TIMEOUT THAT IS GONE.

    Intention: the child takes three times the silence allowed, but beats all
    along, so it answers — and the beats are not part of what it said.
    """
    from warp2.models.backends import command_model
    from warp2.models.patience import Patience
    book = Patience(tmp_path / "p.json")
    book._row("slow")["silence"] = 0.6
    code = ("import sys,time\n"
            "for _ in range(9):\n"
            "    print('working on step', _, file=sys.stderr, flush=True); time.sleep(0.2)\n"
            "print('WARP2_ANSWER=\"done\"', flush=True)\n")
    ask = command_model([sys.executable, "-c", code], name="slow", patience=book)
    said = ask("hi")
    assert "WARP2_ANSWER=" in said and "\n.\n" not in "\n" + said + "\n"
    assert book._rows["slow"]["answered"] == 1


def test_a_child_that_goes_silent_is_ended_and_gets_twice_the_room(tmp_path):
    """Intention: stopped means silent; the work is left open (not reached)."""
    from warp2.models.backends import Unreachable, command_model
    from warp2.models.patience import Patience
    book = Patience(tmp_path / "p.json")
    book._row("stuck")["silence"] = 0.4
    book._write()  # the book is read from disk on every ask (check G1)
    ask = command_model([sys.executable, "-c", "import time; time.sleep(30)"],
                        name="stuck", patience=book)
    with pytest.raises(Unreachable) as caught:
        ask("hi")
    assert caught.value.reached is False
    assert book.silence("stuck") == pytest.approx(0.8)


class _Streaming(BaseHTTPRequestHandler):
    """Intention: a stand-in Ollama that streams its answer in pieces."""

    seen = {}

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"version":"test"}')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Streaming.seen.update(body)
        self.send_response(200)
        self.end_headers()
        for piece in ("def f():", "\n    return 1\n"):
            self.wfile.write((json.dumps({"message": {"content": piece}, "done": False}) + "\n").encode())
        self.wfile.write((json.dumps({"message": {"content": ""}, "done": True}) + "\n").encode())

    def log_message(self, *args):
        pass


def test_the_ollama_child_reads_a_streamed_answer_with_its_own_window():
    """Intention: streamed, the roster's window sent, and the whole answer back."""
    import argparse
    from warp2.models import inference
    server = HTTPServer(("127.0.0.1", 0), _Streaming)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/api/chat"
        args = argparse.Namespace(path=url, name="m", how="ollama", tokens=50,
                                  adapter="", ctx=4096, beat=0.1)
        assert inference._answer(args, "hi") == "def f():\n    return 1\n"
        assert _Streaming.seen["stream"] is True
        assert _Streaming.seen["options"]["num_ctx"] == 4096
    finally:
        server.shutdown()


def test_two_processes_learning_patience_keep_each_others_lessons(tmp_path):
    """Intention: found 2026-10-09 (check G1). The runner and the web lane
    each loaded patience.json once and wrote their whole copy back, so the
    second writer wiped the first one's lesson."""
    from warp2.models.patience import Patience
    book = tmp_path / "patience.json"
    runner, lane = Patience(book), Patience(book)
    before = runner.silence("qwen3:1.7b")
    runner.went_silent("qwen3:1.7b")
    lane.answered("qwen3:1.7b")
    fresh = Patience(book)
    assert fresh.silence("qwen3:1.7b") == 2 * before
    assert lane.silence("qwen3:1.7b") == 2 * before
