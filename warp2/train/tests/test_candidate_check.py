# WARP2/warp2/train/tests/test_candidate_check.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_candidate_check.py
#  Used by   : pytest.
#  Uses      : warp2/train/candidate_check.py.
#  Description:
#    The check after a training round judges the model the round made, keeps
#    the base's score once per benchmark, and calls a round better only when
#    it passed more jobs than what it started from.
#  User intention (Andrew, 2026-09-23):
#    "How is the training even able to fail."
# ============================================================================
from __future__ import annotations

from warp2.train import candidate_check as cc


def _fake(monkeypatch, rates):
    """Intention: the child is replaced by a table of pass rates, and every call is remembered."""
    calls = []

    def child(self, base_model, adapter):
        calls.append(adapter)
        return {"pass_rate": rates[adapter], "passed_tasks": int(rates[adapter] * 3), "total_tasks": 3}
    monkeypatch.setattr(cc.CandidateCheck, "_child", child)
    return calls


def test_the_trained_model_is_checked_and_compared_to_the_base(tmp_path, monkeypatch):
    calls = _fake(monkeypatch, {"/a/new": 2 / 3, cc.BARE: 1 / 3})
    card = cc.CandidateCheck(tmp_path)("qwen3-1.7b", "/a/new")
    assert calls == ["/a/new", cc.BARE]
    assert card["better"] is True and card["against"] == 1 / 3


def test_the_base_is_measured_once_per_benchmark(tmp_path, monkeypatch):
    calls = _fake(monkeypatch, {"/a/one": 0.0, "/a/two": 0.0, cc.BARE: 0.0})
    check = cc.CandidateCheck(tmp_path)
    check("qwen3-1.7b", "/a/one")
    check("qwen3-1.7b", "/a/two")
    assert calls.count(cc.BARE) == 1


def test_a_tie_is_not_an_improvement(tmp_path, monkeypatch):
    _fake(monkeypatch, {"/a/new": 1 / 3})
    assert cc.CandidateCheck(tmp_path)("qwen3-1.7b", "/a/new", against=1 / 3)["better"] is False


def test_a_candidate_never_moves_the_real_fleet():
    model = cc.SingleModel("qwen3-1.7b+a", lambda prompt: "answer")
    assert model.ask("anything", "p") == "answer"
    assert model.record("x", "build", answered=True, accepted=True) == {}
