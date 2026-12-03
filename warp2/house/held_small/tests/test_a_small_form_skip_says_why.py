# WARP3/warp2/house/held_small/tests/test_a_small_form_skip_says_why.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_a_small_form_skip_says_why.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/held_small/text_base.py.
#  Description:
#    A language model that is NOT filled from its small form - no weight
#    files, no small form that matches them, or placed to disk with no memory
#    limits - goes back to its weight files and now SAYS why. Seen
#    2026-11-26: the house started 10:25 UTC held qwen3 and qwen2.5-coder at
#    their whole file sizes, never loaded the small working, and logged
#    nothing. BUILD_LOG 2267.
#  User intention (Andrew, 2026-11-12 09:09, BUILD_LOG 1562): "stored and
#    working from the dehydrated tag form".
# ============================================================================
"""Intention: every silent skip of the small form is said in the log with its reason, and the files are still read."""
import logging

import pytest

from warp2.house.held_small import text_base


class _Door:
    """Intention: a door whose small form is there or not, as each case asks."""

    def __init__(self, tensors) -> None:
        """Intention: what its book would give back."""
        self.tensors = tensors

    def whole(self, _folder, _files):
        """Intention: the tensors, or None when no small form matches."""
        return self.tensors


CASES = [
    ("no files", [], None, {}, "no weight files found"),
    ("no match", ["w.safetensors"], None, {}, "no small form that still matches"),
    ("to disk", ["w.safetensors"], {"t": 1}, {"where": text_base.TO_DISK, "kwargs": {}}, "placed to disk"),
]


@pytest.mark.parametrize("files, tensors, placed, why", [case[1:] for case in CASES], ids=[case[0] for case in CASES])
def test_a_skipped_small_form_says_why(monkeypatch, caplog, files, tensors, placed, why):
    monkeypatch.setattr(text_base, "weight_files", lambda folder, door=None: files)
    with caplog.at_level(logging.WARNING, logger=text_base.__name__):
        assert text_base.TextBase(_Door(tensors)).load("models/m", "float32", placed) is None
    said = [record.getMessage() for record in caplog.records if record.name == text_base.__name__]
    assert said, "the skip was silent"
    assert "m not loaded from its small form" in said[-1] and why in said[-1]
