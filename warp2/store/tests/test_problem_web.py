# WARP2/warp2/store/tests/test_problem_web.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/tests/test_problem_web.py
#  Used by   : pytest
#  Uses      : warp2/store/problem_web.py, warp2/store/store.py,
#              warp2/store/webs.py
#  Description:
#    Tests for the Problem Web engine: incident recording, hotspots, code
#    diagnostics, and WebFormer integration.
#  User intention:
#    The same as the file it tests: see the header of
#    warp2/store/problem_web.py and warp2/store/store.py.
# ============================================================================
"""Tests for the Problem Web engine: incident recording, hotspots, code diagnostics, and WebFormer integration."""
from __future__ import annotations

from pathlib import Path
import pytest

from warp2.store.problem_web import ProblemWeb
from warp2.store.store import Store
from warp2.store.webs import WebFormer


def test_problem_web_record_incident(tmp_path: Path):
    facts_path = tmp_path / "facts.jsonl"
    store = Store(facts_path)
    pweb = ProblemWeb(store=store, state_dir=tmp_path)

    res = pweb.record_incident(
        source="unit_test",
        error_text="SyntaxError: EOL while scanning string literal",
    )
    assert res["node_id"] == "problem:syntax:delimiters:unclosed_string:eol_variant"
    assert res["occurrences"] == 1
    assert "General Error > Syntax & Grammar" in res["path"]

    # Ancestor counts must be updated in ledger
    assert pweb._counts["problem:syntax:delimiters:unclosed_string:eol_variant"] == 1
    assert pweb._counts["problem:syntax:delimiters:unclosed_string"] == 1
    assert pweb._counts["problem:syntax:delimiters"] == 1
    assert pweb._counts["problem:syntax"] == 1
    assert pweb._counts["problem:general"] == 1

    # Record second incident on the same node
    res2 = pweb.record_incident(
        source="unit_test",
        error_text="SyntaxError: EOL while scanning string literal",
    )
    assert res2["occurrences"] == 2
    assert pweb._counts["problem:general"] == 2


def test_problem_web_hotspots(tmp_path: Path):
    pweb = ProblemWeb(state_dir=tmp_path)

    # Record 3 index errors, 2 missing colons, 1 infinite loop
    for _ in range(3):
        pweb.record_incident("eval", "IndexError: list index out of range")
    for _ in range(2):
        pweb.record_incident("eval", "SyntaxError: expected ':'")
    pweb.record_incident("eval", "infinite loop detected in while block")

    hotspots = pweb.get_hotspots(limit=5)
    assert len(hotspots) >= 3
    # Top hotspot must be index error (3 hits)
    top = hotspots[0]
    assert top["node_id"] == "problem:runtime:bounds:index_error"
    assert top["occurrences"] == 3
    assert top["remediation_batch"] == "batch:boundary_conditions"

    # None of the hotspots should be 'root' or 'pillar'
    for h in hotspots:
        assert h["tier"] not in ("root", "pillar")


def test_problem_web_get_tree(tmp_path: Path):
    pweb = ProblemWeb(state_dir=tmp_path)
    pweb.record_incident("test", "ZeroDivisionError: division by zero")

    tree = pweb.get_tree()
    assert tree["web"] == "problem"
    assert tree["root"]["id"] == "problem:general"
    assert tree["root"]["name"] == "General Error"
    assert len(tree["pillars"]) >= 5
    assert tree["total_incidents"] == 1


def test_problem_web_diagnose_code():
    pweb = ProblemWeb()

    # 1. Clean code
    clean_code = "def add(a, b):\n    return a + b\n"
    res_clean = pweb.diagnose_code(clean_code)
    assert len(res_clean) == 1
    assert res_clean[0]["node_id"] == "clean"

    # 2. Syntax error
    bad_syntax = "def broken(\n    return 42"
    res_syntax = pweb.diagnose_code(bad_syntax)
    assert len(res_syntax) == 1
    assert "syntax" in res_syntax[0]["node_id"]

    # 3. Logic: Infinite loop
    loop_code = "while True:\n    x = 1\n"
    res_loop = pweb.diagnose_code(loop_code)
    assert any(f["node_id"] == "problem:logic:loop:infinite_loop" for f in res_loop)

    # 4. Logic: Dead code
    dead_code = "def f():\n    return 1\n    x = 2\n"
    res_dead = pweb.diagnose_code(dead_code)
    assert any(f["node_id"] == "problem:logic:condition:dead_code" for f in res_dead)

    # 5. Contract: Stub marker
    stub_code = "def solve():\n    # your code here\n    pass\n"
    res_stub = pweb.diagnose_code(stub_code)
    assert any(f["node_id"] == "problem:contract:placeholder:stub_marker" for f in res_stub)


def test_problem_web_webformer_registration():
    wf = WebFormer()
    assert "problem" in [w["name"] for w in wf.list_webs()]
    w = wf.get_web("problem")
    assert w is not None
    assert w.name == "problem"
    assert "flaw_signature" in w.allowed_types
    assert "incident" in w.allowed_types
