# WARP3/projects/behemoth_eye/eye/tests/test_the_eye_save_times_its_inside.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_eye_save_times_its_inside.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2531).
#  Uses      : eye/keeping.py (save), eye/save_inside.py (SaveInside), eye/save_phases.py (SavePhaseLog),
#              eye/warp_eye.py (source read only); stdlib json, sys, time, types, pathlib.
#  Description:
#    The Eye's own save (eye_pt on the save line) times its stages - pairs,
#    apart, tidy, kept, home - and counts the pairs and apart parts it saw,
#    left lazy and wrote; the save line carries them as "eye_pt_inside".
#    On the old code keeping.save sets no save_inside_last and add() takes
#    no inside=, so these tests fail there and pass now.
#  User intention (Andrew, 2026-10-16: "get everything to a working state";
#    measure first). Codex 738 via Muse 2931: keep the changed-pair/apart
#    counts and kept-construction/persistence intervals on the receipt.
# ============================================================================
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.save_phases import SavePhaseLog  # noqa: E402


class _Lazy:
    """Intention: a concept whose pair was never woken - the save must leave it alone."""

    def peek_pair(self):
        return None


class _Live:
    """Intention: a concept whose pair is in memory."""

    def __init__(self, pair) -> None:
        self.pair = pair

    def peek_pair(self):
        return self.pair


def _eye():
    """Intention: an Eye with one lazy pair and one live pair, and nothing written yet."""
    return SimpleNamespace(concepts=SimpleNamespace(pairs={"cat": _Lazy(), "dog": _Live(SimpleNamespace(kept=dict))}),
                           concept_activation=None, written={})


def test_the_save_counts_and_times_its_stages(tmp_path, monkeypatch):
    """Intention: lazy and live pairs counted apart, the written ones counted, and each stage given its seconds."""
    monkeypatch.setattr(keeping, "_fingerprint", lambda pair: "f")
    monkeypatch.setattr(keeping, "kept_beside", lambda target: False)
    monkeypatch.setattr(keeping, "keep_beside_only", lambda target, data: None)
    monkeypatch.setattr(keeping, "noted_when_kept", lambda target, pair: True)
    monkeypatch.setattr(keeping, "stamp_beside", lambda target: "s")
    apart_pair = SimpleNamespace(kept=lambda: {})
    monkeypatch.setattr(keeping, "_apart", lambda e: {key: (apart_pair, dict) for key in list(keeping.APART)[:1]})
    monkeypatch.setattr(keeping, "kept", lambda e, apart=True: time.sleep(0.05) or {})
    monkeypatch.setattr(keeping, "keep_home_only", lambda *a, **k: None)
    eye = _eye()
    keeping.save(eye, tmp_path / "eye.pt")
    inside = eye.save_inside_last
    assert inside["counts"] == {"pairs_lazy": 1, "pairs_seen": 1, "pairs_written": 1,
                                "apart_seen": 1, "apart_written": 1}
    assert set(inside["seconds"]) == {"pairs", "apart", "tidy", "kept", "home"}
    assert inside["seconds"]["kept"] >= 0.04


def test_the_line_carries_the_inside(tmp_path):
    """Intention: the save line holds the inside next to the part seconds."""
    inside = {"seconds": {"kept": 1.0}, "counts": {"pairs_written": 2}}
    assert SavePhaseLog(tmp_path).add({"eye_pt": 1.0}, inside=inside) == ""
    line = json.loads((tmp_path / "save_phases.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert line["eye_pt_inside"] == inside


def test_the_warp_eye_save_passes_it():
    """Intention: WarpEye._write_all hands the Eye's last save inside to the log."""
    text = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    assert 'inside=getattr(self.eye, "save_inside_last", None)' in text
