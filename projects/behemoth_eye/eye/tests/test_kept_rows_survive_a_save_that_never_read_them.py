# WARP3/projects/behemoth_eye/eye/tests/test_kept_rows_survive_a_save_that_never_read_them.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_kept_rows_survive_a_save_that_never_read_them.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/kept_rows.py (KeptRows.pack with `before`); the text of
#              eye/warp_eye.py (WarpEye._write_all passes the file on disk).
#  Description:
#    2026-11-08: pending_rows.pt stayed at its empty size (1,309 bytes) while
#    train_pairs turns kept re-reading the whole kept set (12,236 s, then
#    6,200 s and still going). A process that holds no rows (a picture child,
#    which never reads the kept set) packed nothing and wrote that over the
#    file. Now a save carries over the rows on disk for examples it holds none
#    for, when the part's concept names are unchanged. On the old code pack()
#    takes no `before`, so these tests fail there.
#  User intention (Andrew): "Even if it failed it learned" (keep everything,
#    muse-503); compact suffices (muse-510).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.kept_rows import KeptRows  # noqa: E402

EYE_FILE = Path(__file__).resolve().parents[1] / "warp_eye.py"


def _key(array, modality, label):
    """Intention: a stand-in example key (the label is unique here), so the test needs only kept_rows.py."""
    return f"{modality}:{label}"


def _pending(with_rows: bool):
    """Intention: one part with two kept pictures, with their rows or (as a picture child holds them) without."""
    a, b = np.zeros((2, 2), dtype=np.float32), np.ones((2, 2), dtype=np.float32)
    ra, rb = (torch.full((3, 5), 0.25), torch.full((2, 5), -0.5)) if with_rows else (None, None)
    return {"parts: dog": [(a, "picture", "dog nose", 1.0, ra), (b, "picture", "dog ear", 1.0, rb)]}


CLASSES = {"parts: dog": ["dog nose", "dog ear"]}


def test_a_save_with_no_rows_keeps_the_rows_on_disk():
    """Intention: the runner's saved rows survive a later save by a process that never read them."""
    kept = KeptRows(_key, room=lambda: 0)
    on_disk = kept.pack(_pending(True), CLASSES)
    again = kept.pack(_pending(False), CLASSES, on_disk)
    assert len(again["parts: dog"]["rows"]) == 2
    assert torch.equal(dict(again["parts: dog"]["rows"])["picture:dog nose"], dict(on_disk["parts: dog"]["rows"])["picture:dog nose"])


def test_rows_on_disk_under_other_concepts_are_not_carried_over():
    """Intention: a part whose concept names changed carries nothing over; its rows are read again as before."""
    kept = KeptRows(_key, room=lambda: 0)
    on_disk = kept.pack(_pending(True), CLASSES)
    again = kept.pack(_pending(False), {"parts: dog": ["dog nose", "dog ear", "dog tail"]}, on_disk)
    assert "parts: dog" not in again


def test_rows_held_now_win_over_rows_on_disk():
    """Intention: an example this process read again saves its new rows, not the old ones."""
    kept = KeptRows(_key, room=lambda: 0)
    on_disk = kept.pack(_pending(True), CLASSES)
    fresh = _pending(True)
    fresh["parts: dog"][0] = fresh["parts: dog"][0][:4] + (torch.full((3, 5), 0.75),)
    again = dict(kept.pack(fresh, CLASSES, on_disk)["parts: dog"]["rows"])
    assert float(again["picture:dog nose"][0, 0]) == 0.75


def test_the_eye_save_passes_the_file_on_disk():
    """Intention: WarpEye._write_all reads the rows file and hands it to pack() before writing over it."""
    text = EYE_FILE.read_text(encoding="utf-8")
    assert "before = self._read_torch(FILE, {})" in text
    assert "self._classes_of(), before)" in text
