# WARP3/projects/behemoth_eye/eye/tests/test_a_failed_solver_keeps_its_matrix.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_failed_solver_keeps_its_matrix.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/hierarchy/split.py; torch, numpy.
#  Description:
#    The 16:22 UTC eigh failure kept only its message. When a solver fails
#    inside a hierarchy split, the matrix it failed on is kept (compressed),
#    one line in eigen_failures.jsonl names it with shape, finite count and
#    which solver failed, and when both solvers fail the raised error says
#    where the matrix is.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    (Claude-606 claimed this evidence on the relay, 2026-11-18.)
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.hierarchy import split  # noqa: E402
split_module = sys.modules["behemoth_eye.eye.hierarchy.split"]


def _two_kinds() -> torch.Tensor:
    """Intention: names 0,1 together, names 2,3 together, the two kinds apart."""
    return torch.tensor([[0.0, 1.0, -1.0, -1.0], [1.0, 0.0, -1.0, -1.0],
                         [-1.0, -1.0, 0.0, 1.0], [-1.0, -1.0, 1.0, 0.0]], dtype=torch.float64)


def _broken_torch(_):
    """Intention: torch's solver failing the way it did at 16:22 UTC."""
    raise getattr(torch.linalg, "LinAlgError", RuntimeError)("linalg.eigh: The algorithm failed to converge")


def test_torch_failing_keeps_the_matrix_and_names_it(monkeypatch, tmp_path):
    monkeypatch.setattr(split_module, "FAILURES", {"dir": tmp_path}, raising=False)
    monkeypatch.setattr(split_module.torch.linalg, "eigh", _broken_torch)
    side, gain = split(_two_kinds())
    assert gain > 0.0
    lines = (tmp_path / "eigen_failures.jsonl").read_text(encoding="utf-8").splitlines()
    note = json.loads(lines[-1])
    assert note["solver"] == "torch" and note["shape"] == [4, 4] and note["finite"] == 16
    assert "failed to converge" in note["error"]
    kept = numpy.load(note["matrix"])["matrix"]
    assert kept.shape == (4, 4) and numpy.allclose(kept, kept.T)
    print(f"\n  [OK] torch failed; matrix kept at {Path(note['matrix']).name}")


def test_both_failing_raises_with_where_the_matrix_is(monkeypatch, tmp_path):
    monkeypatch.setattr(split_module, "FAILURES", {"dir": tmp_path}, raising=False)
    monkeypatch.setattr(split_module.torch.linalg, "eigh", _broken_torch)

    def broken_numpy(_):
        raise numpy.linalg.LinAlgError("Eigenvalues did not converge")

    monkeypatch.setattr(numpy.linalg, "eigh", broken_numpy)
    with pytest.raises(numpy.linalg.LinAlgError) as caught:
        split(_two_kinds())
    assert "matrix kept at" in str(caught.value)
    notes = [json.loads(x) for x in (tmp_path / "eigen_failures.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [n["solver"] for n in notes] == ["torch", "numpy"]
    assert Path(notes[-1]["matrix"]).exists() and notes[-1]["matrix"] in str(caught.value)
    print("\n  [OK] both failed; the error names the kept matrix")


def test_a_matrix_that_cannot_be_saved_does_not_end_the_step(monkeypatch, tmp_path):
    blocked = tmp_path / "a_file_not_a_folder"
    blocked.write_text("x", encoding="utf-8")
    monkeypatch.setattr(split_module, "FAILURES", {"dir": blocked}, raising=False)
    monkeypatch.setattr(split_module.torch.linalg, "eigh", _broken_torch)
    side, gain = split(_two_kinds())
    assert gain > 0.0
    print("\n  [OK] save failed, the split still cut")
