# WARP3/warp2/house/held_small/tests/test_an_adapter_file_read_says_why.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_an_adapter_file_read_says_why.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/held_small/{adapter_on,model_files}.py.
#  Description:
#    When an adapter is not put on from its small form and its file is read
#    instead, the house log says so and why - in every case, not only when
#    something raised. Codex 713 asked which way the failed qwen3 load came
#    (AdapterOn or the PeftModel fallback); two of the ways left no line, so
#    the record could not tell. BUILD_LOG 2449.
#  User intention (Andrew, 2026-11-12 09:09, BUILD_LOG 1562): "stored and
#    working from the dehydrated tag form".
# ============================================================================
"""Intention: each way AdapterOn hands the adapter back to its file says so in the log, with why."""
import logging
import sys
import types

import pytest

from warp2.house.held_small import adapter_on


class _Door:
    """Intention: a door whose book answers as each case needs."""

    def __init__(self, whole, still=True) -> None:
        """Intention: what the book holds, and whether the file stayed the same."""
        self._whole, self._still = whole, still

    def whole(self, *_args):
        """Intention: the kept tensors, or None."""
        return self._whole

    def tensor(self, kept):
        """Intention: a kept tensor as itself."""
        return kept

    def still(self, *_args):
        """Intention: whether the file is unchanged."""
        return self._still


CASES = [
    ("no file", [], _Door(None), "not found"),
    ("no whole copy", ["a.safetensors"], _Door(None), "no whole copy"),
    ("written again", ["a.safetensors"], _Door({"w": 1}, still=False), "written again"),
]


@pytest.mark.parametrize("case, files, door, why", CASES, ids=[case[0] for case in CASES])
def test_an_adapter_file_read_says_why(monkeypatch, caplog, case, files, door, why):
    import warp2.house.held_small.model_files as model_files
    monkeypatch.setattr(model_files, "model_files", lambda *_a, **_k: list(files))
    monkeypatch.setitem(sys.modules, "peft", types.SimpleNamespace(PeftModel=object))
    with caplog.at_level(logging.WARNING, logger=adapter_on.__name__):
        assert adapter_on.AdapterOn(door).load(object(), "adapters/qwen3-1.7b") is None
    said = [r.getMessage() for r in caplog.records if r.name == adapter_on.__name__]
    assert said, f"{case}: the file is read with no line saying so"
    assert "qwen3-1.7b adapter not put on from its small form" in said[-1] and why in said[-1]
