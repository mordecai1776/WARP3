# WARP3/projects/behemoth_eye/eye/held_small/tests/test_home_save_splits_its_stages.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_home_save_splits_its_stages.py
#  Used by   : CHECK_FIXES.bat, pytest (BUILD_LOG 2536).
#  Uses      : torch, eye/held_small/door.py (PairDoor.keep_only, keep_home_only),
#              eye/keeping.py (save), stdlib sys, types, pathlib.
#  Description:
#    keep_only gives the seconds of its own stages (write, read_back,
#    let_go) and the small form's bytes, and the Eye's save puts them on
#    its inside as "home_parts". On the old code keep_only gave None and
#    the save carried no home_parts, so these tests fail there.
#  User intention (Andrew, 2026-10-16: "get everything to a working state";
#    measure first). Codex 742 via Muse 2944: home dominates the save.
# ============================================================================
"""The Eye's home save says what each of its own stages cost."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.door import PairDoor  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402


def test_keep_only_gives_its_stage_seconds_and_bytes(tmp_path):
    """Intention: write, read_back and let_go are timed, and the bytes written are counted."""
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    door = PairDoor(pairs)
    parts = door.keep_only(pairs / "one.pt", {"w": torch.ones(4, 4), "seen": 3})
    door.close()
    assert isinstance(parts, dict)
    assert set(parts) == {"write", "read_back", "let_go", "bytes"}
    assert parts["bytes"] > 0 and all(parts[k] >= 0 for k in ("write", "read_back", "let_go"))


def test_the_eye_save_carries_home_parts(tmp_path, monkeypatch):
    """Intention: what keep_home_only gives is on save_inside_last as home_parts."""
    monkeypatch.setattr(keeping, "_apart", lambda e: {})
    monkeypatch.setattr(keeping, "kept", lambda e, apart=True: {})
    given = {"write": 1.0, "read_back": 2.0, "let_go": 0.5, "bytes": 9}
    monkeypatch.setattr(keeping, "keep_home_only", lambda *a, **k: dict(given))
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={}), concept_activation=None, written={})
    keeping.save(eye, tmp_path / "eye.pt")
    assert eye.save_inside_last["home_parts"] == given
