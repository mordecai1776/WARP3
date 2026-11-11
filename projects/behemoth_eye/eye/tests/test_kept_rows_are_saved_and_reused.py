# WARP2/projects/behemoth_eye/eye/tests/test_kept_rows_are_saved_and_reused.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_kept_rows_are_saved_and_reused.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/kept_rows.py (KeptRows, needs_reading), eye/warp_eye.py
#              (WarpEye.pending, WarpEye._write_all); torch, numpy.
#  Description:
#    The kept set's rows were never saved, so after every restart the first
#    train_pairs turn read the whole kept set again (2026-11-07: 12,236 s,
#    2.9x usual). Now they are saved compact in pending_rows.pt, stamped with
#    the part's concept names, and put back when the Eye opens its kept set.
#    On the old code WarpEye.pending gives every example rows None, so the
#    restore test fails there.
#  User intention (Andrew): "Even if it failed it learned" (muse-503); compact
#    suffices (muse-510).
# ============================================================================
from __future__ import annotations

import inspect
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.kept_rows import FILE, KeptRows, needs_reading  # noqa: E402
from projects.behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


def _pending():
    """Intention: one part with two kept pictures, each with its rows."""
    a, b = np.zeros((2, 2), dtype=np.float32), np.ones((2, 2), dtype=np.float32)
    return {"parts: dog": [(a, "picture", "dog nose", 1.0, torch.full((3, 5), 0.25)),
                           (b, "picture", "dog ear", 1.0, torch.full((2, 5), -0.5))]}


def test_rows_come_back_on_their_examples_when_the_stamp_matches():
    """Intention: packed then restored onto the same examples with no rows, each gets its own rows back."""
    pending, classes = _pending(), {"parts: dog": ["dog nose", "dog ear"]}
    kept = KeptRows(WarpEye._example_key)
    stored = kept.pack(pending, classes)
    bare = {p: [i[:4] + (None,) for i in items] for p, items in pending.items()}
    assert kept.restore(bare, stored, classes) == 2
    for old, new in zip(pending["parts: dog"], bare["parts: dog"]):
        assert new[4].dtype == torch.float32 and torch.equal(new[4], old[4])


def test_a_part_whose_concepts_changed_gets_nothing_back():
    """Intention: a stamp that is not the part's names now gives no rows; they are read again as before."""
    pending = _pending()
    kept = KeptRows(WarpEye._example_key)
    stored = kept.pack(pending, {"parts: dog": ["dog nose", "dog ear"]})
    bare = {p: [i[:4] + (None,) for i in items] for p, items in pending.items()}
    assert kept.restore(bare, stored, {"parts: dog": ["dog nose", "dog ear", "dog tail"]}) == 0
    assert all(i[4] is None for i in bare["parts: dog"])


def test_free_memory_for_one_keeps_the_newest_and_leaves_the_rest_to_be_read_again():
    """Intention: no set cap; when the measured free memory fits only one example's rows, the newest is kept."""
    stored = KeptRows(WarpEye._example_key, room=lambda: 2 * 10).pack(_pending(), {"parts: dog": []})
    assert len(stored["parts: dog"]["rows"]) == 1


def test_unmeasured_memory_holds_nothing_back():
    """Intention: when free memory cannot be measured, every example's rows are saved."""
    stored = KeptRows(WarpEye._example_key, room=lambda: 0).pack(_pending(), {"parts: dog": []})
    assert len(stored["parts: dog"]["rows"]) == 2


def test_a_row_of_another_width_is_read_again():
    """Intention: no rows, or rows of a width the Eye no longer reads at, are read again."""
    assert needs_reading(None, 5)
    assert needs_reading(torch.zeros(2, 4), 5)
    assert not needs_reading(torch.zeros(2, 5), 5)


def test_the_eye_opens_its_kept_set_with_the_saved_rows(tmp_path):
    """Intention: pending.pt (rows None) beside pending_rows.pt: WarpEye.pending has the rows back."""
    pending, classes = _pending(), {"parts: dog": ["dog nose", "dog ear"]}
    torch.save({p: [i[:4] + (None,) for i in items] for p, items in pending.items()}, tmp_path / "pending.pt")
    torch.save(KeptRows(WarpEye._example_key).pack(pending, classes), tmp_path / FILE)
    eye = WarpEye.__new__(WarpEye)
    eye.home, eye.device, eye._pending = tmp_path, torch.device("cpu"), None
    eye.parts = {"parts: dog": {"classes": ["dog nose", "dog ear"]}}
    got = eye.pending["parts: dog"]
    assert all(isinstance(i[4], torch.Tensor) for i in got)
    assert torch.equal(got[0][4], pending["parts: dog"][0][4])


def test_a_save_writes_the_rows_file():
    """Intention: the Eye's whole save writes the kept rows beside pending.pt."""
    assert "KeptRows(" in inspect.getsource(WarpEye._write_all)
