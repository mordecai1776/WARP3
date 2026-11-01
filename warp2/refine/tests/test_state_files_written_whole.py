# WARP2/warp2/refine/tests/test_state_files_written_whole.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/tests/test_state_files_written_whole.py
#  Used by   : pytest.
#  Uses      : warp2/refine/block.py, warp2/refine/recipe.py,
#              warp2/store/web_keeper.py, warp2/models/lifecycle/tend.py.
#  Description:
#    The state files that silently started over after a torn write are now
#    written whole and moved into place; no plain write_text is left in them.
#  User intention (Andrew): a torn file must never look like a fresh one
#    (check G3, 2026-10-09; defect rule 9).
# ============================================================================
from __future__ import annotations

import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_no_plain_write_is_left_in_these_state_files():
    for rel in ("warp2/refine/block.py", "warp2/refine/recipe.py",
                "warp2/store/web_keeper.py", "warp2/models/lifecycle/tend.py"):
        assert ".write_text(" not in (ROOT / rel).read_text(encoding="utf-8"), rel


def test_a_refinement_block_is_written_whole_and_reads_back(tmp_path):
    from warp2.refine.block import BlockFiles
    files = BlockFiles(tmp_path, "test")
    files.write([{"id": 1}], [{"id": 2}], [], {"g": [1]}, {"rows": 2})
    home = Path(files.home)
    assert json.loads((home / "block.jsonl").read_text().splitlines()[0]) == {"id": 1}
    assert json.loads(gzip.decompress((home / "cold.jsonl.gz").read_bytes()).decode().splitlines()[0]) == {"id": 2}
    assert json.loads((home / "manifest.json").read_text()) == {"rows": 2}
