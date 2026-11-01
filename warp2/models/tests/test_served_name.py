# WARP2/warp2/models/tests/test_served_name.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/tests/test_served_name.py
#  Used by   : pytest.
#  Uses      : warp2/models/roster.py (served_name, _isolated).
#  Description:
#    An Ollama entry whose roster name is not the server's name is asked by
#    the server's name.
#  User intention (Andrew, 2026-09-25):
#    "watch for errors or things that can be improved". Measured that night:
#    candidate_fast_coder came back "(said nothing)" on every judge turn.
# ============================================================================
from __future__ import annotations

from warp2.models import roster


def _sent_name(entry, name, monkeypatch):
    """Intention: the --name the child would be started with."""
    seen = {}
    monkeypatch.setattr(roster, "command_model",
                        lambda cmd, **kw: seen.setdefault("cmd", cmd) and (lambda p: ""))
    roster._isolated(entry, name, stop=None, patience=object())
    cmd = seen["cmd"]
    return cmd[cmd.index("--name") + 1]


def test_the_server_is_asked_by_its_own_name(monkeypatch):
    entry = {"name": "candidate_fast_coder", "how": "ollama", "ollama_model": "qwen3:1.7b",
             "path": "http://127.0.0.1:11434/api/chat"}
    assert _sent_name(entry, "candidate_fast_coder", monkeypatch) == "qwen3:1.7b"
    print("\n  [OK] candidate_fast_coder is asked for as qwen3:1.7b, the name Ollama knows")


def test_an_entry_without_a_server_name_is_unchanged(monkeypatch):
    entry = {"name": "qwen3:4b", "how": "ollama", "path": "http://127.0.0.1:11434/api/chat"}
    assert _sent_name(entry, "qwen3:4b", monkeypatch) == "qwen3:4b"
    direct = {"name": "x", "how": "direct", "ollama_model": "y", "path": "/m"}
    assert _sent_name(direct, "x", monkeypatch) == "x"
    print("\n  [OK] every other entry keeps its own name")
