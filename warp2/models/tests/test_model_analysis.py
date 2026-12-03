# WARP3/warp2/models/tests/test_model_analysis.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_model_analysis.py
#  Used by   : pytest.
#  Uses      : warp2/models/analysis.py, warp2/store/store.py.
#  Description:
#    Tests for Model Analysis: empirical fingerprinting from receipts,
#    inflection point detection, causal attribution to training events,
#    and targeted remediation prescriptions.
#  User intention (Andrew, 2026-09-15):
#    "Model analsis. We have enough data to clasify models in a number of
#    ways from their actions and define points where they change and trace
#    back that change to the training of individual things. This will go with
#    the weighting of training to define what a model lacks and give some path
#    through previous action to get there or at least a educated guess of
#    sorts."
# ============================================================================
from __future__ import annotations

from warp2.models.analysis import ModelAnalyzer, ModelFingerprint, InflectionPoint


def test_fingerprint_from_receipts():
    analyzer = ModelAnalyzer()

    receipts = [
        {"model": "qwen3:4b", "outcome": "ok", "syntax_error": False, "gate_accepted": True},
        {"model": "qwen3:4b", "outcome": "refused", "syntax_error": False, "failure_type": "contract_violation"},
        {"model": "qwen3:4b", "outcome": "refused", "syntax_error": True, "failure_type": "missing_imports"},
        {"model": "qwen3:4b", "outcome": "refused", "syntax_error": False, "failure_type": "missing_imports"},
    ]

    fp = analyzer.fingerprint("qwen3:4b", receipts=receipts)
    assert fp.model == "qwen3:4b"
    assert fp.total_trials == 4
    assert fp.success_rate == 0.25
    assert fp.syntax_rate == 0.75  # 3 of 4 had no syntax error
    assert "missing_imports" in fp.signature_flaws


def test_detect_inflections():
    analyzer = ModelAnalyzer()

    # Sequence of 10 receipts: 5 failures followed by 5 successes (jump delta +1.0)
    records = []
    for i in range(5):
        records.append({"ts": f"2026-09-15T10:0{i}:00Z", "outcome": "refused"})
    for i in range(5, 10):
        records.append({"ts": f"2026-09-15T10:0{i}:00Z", "outcome": "ok"})

    inflections = analyzer.detect_inflections("qwen3:4b", records, window_size=5, min_delta=0.5)
    assert len(inflections) == 1
    inf = inflections[0]
    assert inf.delta == 1.0
    assert inf.before_rate == 0.0
    assert inf.after_rate == 1.0


def test_trace_to_training_and_remediation(tmp_path):
    from warp2.store.store import Store

    store = Store(tmp_path)
    # Record a preceding checkpoint promotion fact
    store.assert_fact(
        subject="train:qwen3:4b",
        relation="has",
        attr="checkpoint",
        value="checkpoint-0004-logic_tuning",
        valid_from="2026-09-15T09:59:00Z",
    )

    analyzer = ModelAnalyzer(store=store)
    inflection = InflectionPoint(
        model="qwen3:4b",
        timestamp="2026-09-15T10:05:00Z",
        metric="task_success",
        before_rate=0.2,
        after_rate=0.8,
    )

    training_cause = analyzer.trace_to_training(inflection)
    assert training_cause["checkpoint"] == "checkpoint-0004-logic_tuning"
    assert training_cause["causal_link"] == "preceded_inflection"

    # Test prescription matching flaws
    fp = ModelFingerprint(
        model="qwen3:4b",
        signature_flaws=["missing_imports", "gate_obligation_failed"],
    )
    prescriptions = analyzer.prescribe_remediation("qwen3:4b", fingerprint=fp)
    assert len(prescriptions) == 2
    assert any("syntax" in p["prescribed_batch"] or "imports" in p["flaw"] for p in prescriptions)
    assert any("gate" in p["prescribed_batch"] for p in prescriptions)
