# WARP2/warp2/train/tests/test_blocks_are_read_from_the_end.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_blocks_are_read_from_the_end.py
#  Used by   : pytest.
#  Uses      : warp2/train/training_blocks.py (_lines_from_end).
#  Description:
#    The blocks file is read from its end a block at a time: every line comes
#    back, newest first, whole across block edges, the same lines a full read
#    gave — and a reader that stops early never reads the rest.
#  User intention (Andrew, 2026-11-01): "if you see a problem fix a problem"
#    (the window held 8.9 GB reading an 809 MB blocks file every 25 s).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from warp2.train.training_blocks import _lines_from_end  # noqa: E402


def test_every_line_comes_back_newest_first_across_block_edges(tmp_path):
    path = tmp_path / "blocks.jsonl"
    rows = [f'{{"n": {i}, "words": "{"é" * (i % 7)}"}}' for i in range(200)]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    full = [line for line in reversed(path.read_text(encoding="utf-8").splitlines()) if line.strip()]
    for block in (5, 16, 1 << 20):
        assert [line for line in _lines_from_end(path, block) if line.strip()] == full


def test_stopping_early_does_not_need_the_rest(tmp_path):
    path = tmp_path / "blocks.jsonl"
    path.write_bytes(b"old\r\n" * 10000 + b"new one\r\nnewest\r\n")
    got = []
    for line in _lines_from_end(path, 64):
        if line:
            got.append(line)
        if len(got) == 2:
            break
    assert got == ["newest", "new one"]
