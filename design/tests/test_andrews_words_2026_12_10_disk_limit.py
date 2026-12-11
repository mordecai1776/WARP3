# WARP3/design/tests/test_andrews_words_2026_12_10_disk_limit.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_andrews_words_2026_12_10_disk_limit.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md, warp2/room/footprint.py.
#  Description:
#    Andrew's words of 2026-12-10 (ANDREW_DESIGN.md): "The warp should have a 200 gb limit it trys to stay at", and
#    "I have never said to limit the eye nor not the kg". The limit is 200 GB unless set, and steering back to it
#    never deletes: the only acts are the disk's own compression and the sweep of spills whose process ended.
#  User intention (Andrew, 2026-12-10 22:07): "The warp should have a 200 gb limit it trys to stay at"
# ============================================================================
"""The warp has a 200 GB limit it tries to stay at, and staying at it loses nothing."""
from __future__ import annotations

import inspect
from pathlib import Path

from warp2.room import footprint

ROOT = Path(__file__).resolve().parents[2]


def test_his_words_are_written_in_his_design():
    """Intention: his exact words are in ANDREW_DESIGN.md."""
    text = (ROOT / "design" / "ANDREW_DESIGN.md").read_text(encoding="utf-8")
    assert "The warp should have a 200 gb limit it trys to stay at" in text
    assert "This is why we build in safeguards find out why it filled up my computer fix it" in text


def test_the_limit_is_200_gb_unless_set(monkeypatch):
    """Intention: 200 GB, his number, unless the setting names another."""
    monkeypatch.delenv(footprint.LIMIT_SETTING, raising=False)
    assert footprint.limit_bytes() == 200 * 2**30


def test_staying_at_the_limit_deletes_nothing():
    """Intention: the steer compresses and sweeps orphaned spills; it never removes a kept file or folder."""
    code = inspect.getsource(footprint)
    for remove in ("unlink(", "rmtree(", "os.remove(", "rmdir("):
        assert remove not in code, remove
