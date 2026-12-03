# WARP3/warp2/house/tests/test_a_house_oom_keeps_its_lesson.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_oom_keeps_its_lesson.py
#  Used by   : pytest.
#  Uses      : warp2/house/tag_lora.py (TagLora) with a tiny CPU model; pytest, torch.
#  Description:
#    An out-of-memory failure keeps the lesson shape it failed on and raises the same failure again.
#  User intention: keep the evidence of an out-of-memory failure so it can be looked at afterwards (receipt 19202).
# ============================================================================
"""Intention: an OOM keeps the actual lesson shape and re-raises the same failure.

Uses TagLora with a tiny CPU model; no production model or GPU is loaded.
"""
import json
from types import SimpleNamespace

import pytest
import torch

from warp2.house.tag_lora import TagLora


def test_backward_oom_keeps_shape_and_same_exception(tmp_path, monkeypatch):
    """Intention: the failed backward's evidence survives the child's exit."""
    failure = torch.OutOfMemoryError("CUDA out of memory: fixture")

    class Loss:
        def backward(self):
            """Intention: fail where the observed house turn failed."""
            raise failure

    class Model(torch.nn.Module):
        def __init__(self):
            """Intention: one real parameter for the unchanged optimiser."""
            super().__init__()
            self.weight = torch.nn.Parameter(torch.zeros(1))

        def forward(self, input_ids, labels):
            """Intention: check the actual tensors whose shapes must be recorded."""
            assert input_ids.shape == labels.shape == (1, 3)
            return SimpleNamespace(loss=Loss())

    lora = TagLora(tmp_path, tmp_path / "state", {"name": "tiny", "path": str(tmp_path)})
    lora._turn = "2026-11-18T12:04:54Z"
    monkeypatch.setattr(TagLora, "_pair", staticmethod(lambda tokenizer, lesson: ([1, 2, 3], [-100, 2, 3])))
    with pytest.raises(torch.OutOfMemoryError) as got:
        lora._learn(Model(), None, [{"key": "lesson-key"}])
    assert got.value is failure
    files = list((tmp_path / "state" / "diagnostics" / "house_tag_oom").glob("*.json"))
    assert len(files) == 1
    evidence = json.loads(files[0].read_text(encoding="utf-8"))
    assert evidence["model"] == "tiny" and evidence["turn"] == lora._turn
    assert evidence["lesson"]["key"] == "lesson-key"
    assert evidence["lesson"]["input_shape"] == evidence["lesson"]["label_shape"] == [1, 3]
    assert evidence["before_backward"]["cuda"] is None
    assert evidence["pid"] > 0 and evidence["at"]


def test_cuda_probe_reports_actual_values_and_process_probe_errors(monkeypatch):
    """Intention: CUDA values are measured; an unavailable process probe is an explicit error."""
    from warp2.house.tag_oom import memory, processes
    import subprocess
    monkeypatch.setattr(torch.cuda, "mem_get_info", lambda device: (11, 29))
    monkeypatch.setattr(torch.cuda, "memory_allocated", lambda device: 7)
    monkeypatch.setattr(torch.cuda, "memory_reserved", lambda device: 13)
    got = memory(torch.device("cuda:0"))
    assert got["cuda"] == {"allocated_bytes": 7, "reserved_bytes": 13, "free_bytes": 11, "total_bytes": 29}

    def unavailable(*args, **kwargs):
        """Intention: a machine without nvidia-smi keeps that reason."""
        raise FileNotFoundError("fixture no nvidia-smi")

    monkeypatch.setattr(subprocess, "run", unavailable)
    assert "fixture no nvidia-smi" in processes()["error"]
