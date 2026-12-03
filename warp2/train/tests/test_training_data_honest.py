# WARP3/warp2/train/tests/test_training_data_honest.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_training_data_honest.py
#  Used by   : pytest.
#  Uses      : warp2/train/weights.py, warp2/train/outputs_rows.py,
#              warp2/train/dataset.py.
#  Description:
#    Training data says what it is: an example's own weight reaches the
#    trainer, a missing score is not a perfect one, answers to the checks are
#    never trained on, and synthetic rows stand beside real ones without
#    outweighing them.
#  User intention (Andrew): training on verified work, weighted; "the corpus is
#    everything known, each with its own weight" (checks A4, A5, A6).
# ============================================================================
from __future__ import annotations

from warp2.train.dataset import beside_real
from warp2.train.outputs_rows import OutputsRows
from warp2.train.weights import Weighing


def test_an_examples_own_weight_reaches_the_product():
    weighing = Weighing()
    heavy = weighing.weigh({"weight": 5.0, "instruction": "a", "response": "b"})
    light = weighing.weigh({"weight": 0.05, "instruction": "a", "response": "b"})
    assert heavy["weight"] > light["weight"]
    assert heavy["because"]["own"] == 5.0


def _rows(tmp_path):
    rows = OutputsRows.__new__(OutputsRows)
    rows._text = lambda digest: str(digest or "")
    return rows


def test_a_missing_score_is_not_a_perfect_one(tmp_path):
    rows = _rows(tmp_path)
    passed = rows.example({"id": "a1", "prompt": "write x", "answer": "x = 1"},
                          {"passed": True, "score": None, "faults": [], "how": "gate"})
    assert "temp_weight" not in passed


def test_answers_to_the_checks_are_never_trained_on(tmp_path):
    rows = _rows(tmp_path)
    for how in ("held-out check", "benchmark check"):
        assert rows.example({"id": "a1", "prompt": "p", "answer": "a"},
                            {"passed": True, "score": 1.0, "faults": [], "how": how}) is None


def test_synthetic_rows_stand_beside_real_ones_and_never_outweigh_them():
    real = [{"weight": w} for w in (1.0, 2.0, 3.0)]
    made = [{"weight": 1.7, "synthetic": True} for _ in range(9)]
    out = beside_real(real + made)
    synthetic = [e for e in out if e.get("synthetic")]
    assert len(out) == 12 and len(synthetic) == 9
    assert all(e["weight"] <= 2.0 * 3 / 12 + 1e-9 for e in synthetic)
    assert beside_real(made) == []
