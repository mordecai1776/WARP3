# WARP3/warp2/tags/tests/test_an_unusable_proposal_keeps_its_answer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/tests/test_an_unusable_proposal_keeps_its_answer.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/proposals.py (turn).
#  Description:
#    When the proposing model's answer is not a proposal, the proposals log
#    keeps what it said (cut to ANSWER_KEPT), so why can be measured.
#  User intention (Andrew, 2026-10-16): measure first, then fix. BUILD_LOG 2471.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from warp2.chat_learning import asking  # noqa: E402
from warp2.make.agents import who as who_mod  # noqa: E402
from warp2.tags import proposals  # noqa: E402


class _Store:
    """Intention: a store with one new fact and a state folder."""

    def __init__(self, state):
        self.state = state

    def facts(self, after_id=0, subject_not_begins=()):
        """Intention: one fact written since the last turn."""
        return [{"id": after_id + 1, "attr": "status"}]


def _turn(tmp_path, monkeypatch, said):
    """Intention: one proposal turn whose model answers `said`; the row it logged."""
    store_dir = tmp_path / "store"
    (store_dir / "tags").mkdir(parents=True)
    monkeypatch.setattr(asking, "ask", lambda fleet, model, text: said)
    monkeypatch.setattr(who_mod, "who", lambda fleet, ledger, role: "m1")
    monkeypatch.setattr(who_mod, "played", lambda ledger, role, model, score: None)
    book = SimpleNamespace(types={})
    ledger = SimpleNamespace(save=lambda: None)
    row = proposals.turn(_Store(store_dir), SimpleNamespace(), book, ledger)
    logged = json.loads((store_dir / "tags" / "proposals.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    return row, logged


def test_an_unusable_answer_is_kept_as_said(tmp_path, monkeypatch):
    """Intention: the model's words are in the logged row when they were not a proposal."""
    row, logged = _turn(tmp_path, monkeypatch, "<think>I should pick a name</think> Sorry, I cannot.")
    assert row["did"] == "unusable" and logged["did"] == "unusable"
    assert logged["answer"] == "<think>I should pick a name</think> Sorry, I cannot."


def test_a_long_unusable_answer_is_cut(tmp_path, monkeypatch):
    """Intention: only the first ANSWER_KEPT characters are kept."""
    _row, logged = _turn(tmp_path, monkeypatch, "x" * (proposals.ANSWER_KEPT + 500))
    assert len(logged["answer"]) == proposals.ANSWER_KEPT


def test_an_empty_answer_is_kept_as_empty(tmp_path, monkeypatch):
    """Intention: no answer at all is logged as an empty answer, not a crash."""
    _row, logged = _turn(tmp_path, monkeypatch, None)
    assert logged["did"] == "unusable" and logged["answer"] == ""
