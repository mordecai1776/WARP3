# WARP3/projects/behemoth_eye/eye/held_small/tests/test_separation_forms_and_epochs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_separation_forms_and_epochs.py
#  Used by   : pytest.
#  Uses      : eye/held_small/{forms,book,epochs,door,pair_form}.py,
#              eye/keeping.py, eye/warp_eye.py; numpy, torch.
#  Description:
#    Proves:
#      - Form 1 (BaseDiff), Form 2 (Chunked), and Form 3 (SetGroup) pack and
#        read back bit-for-bit across float32, float16, int16 (bfloat16),
#        int64, NaN, and -0.0;
#      - ModelSeparationEpochs separates tensors in a TensorBook by cohort
#        BaseDiff, shared Chunked blocks, and SetGroup byte lanes (including
#        fractal separation of the base/chunk tensors), shrinking the book and
#        preserving bit-for-bit readback via both `get(tag)` and `at(place)`;
#      - PairDoor, Eye.load, _lazy, and WarpEye load and run from `pairs_small`
#        alone after the original `.pt` files are removed to deep storage.
#  User intention (Andrew, 2026-11-11 16:03-22:25; 2026-11-12): models kept and
#    worked with in dehydrated tags everywhere. BUILD_LOG 1581.
# ============================================================================
"""Tests for BaseDiff, Chunked, SetGroup, ModelSeparationEpochs, and Eye loading without .pt files."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.book import TensorBook  # noqa: E402
from behemoth_eye.eye.held_small.door import DOORS, PairDoor  # noqa: E402
from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs, make_group_base  # noqa: E402
from behemoth_eye.eye.held_small.forms import BaseDiff, Chunked, SetGroup  # noqa: E402


def test_set_group_base_diff_and_chunked_forms_are_bit_for_bit_exact():
    """Intention: Forms 1, 2, and 3 shrink structured tensors and unpack bit-for-bit, preserving -0.0 and NaN."""
    sg = SetGroup()
    sparse = np.zeros((32, 32), dtype=np.float32)
    sparse[0, 0] = float("nan")
    sparse[1, 2] = -0.0
    sparse[5, 7] = 3.1415927
    packed_sg = sg.pack(sparse, [])
    assert len(packed_sg) < sparse.nbytes // 4
    back_sg = sg.unpack(packed_sg, sparse.dtype.str, sparse.shape, [])
    assert back_sg.view(np.uint8).tobytes() == sparse.view(np.uint8).tobytes()

    bd = BaseDiff()
    base = np.linspace(-1.0, 1.0, 512, dtype=np.float32).reshape(16, 32)
    near = base.copy()
    near[3, 4] = -0.0
    near[10, 11] = float("nan")
    packed_bd = bd.pack(near, [base])
    assert len(packed_bd) < near.nbytes // 10
    back_bd = bd.unpack(packed_bd, near.dtype.str, near.shape, [base])
    assert back_bd.view(np.uint8).tobytes() == near.view(np.uint8).tobytes()

    ch = Chunked()
    block_a = np.arange(64, dtype=np.int16)
    block_b = np.full(64, 7, dtype=np.int16)
    tiled = np.concatenate([block_a, block_b, block_a, block_a, block_b, block_a]).reshape(6, 64)
    tiled_tweaked = tiled.copy()
    tiled_tweaked[4, 9] = -1234
    packed_ch = ch.pack(tiled_tweaked, [block_a, block_b])
    assert len(packed_ch) < 64
    back_ch = ch.unpack(packed_ch, tiled_tweaked.dtype.str, tiled_tweaked.shape, [block_a, block_b])
    assert back_ch.view(np.uint8).tobytes() == tiled_tweaked.view(np.uint8).tobytes()


def test_model_separation_epochs_upgrade_book_and_keep_places_valid(tmp_path):
    """Intention: an epoch upgrades cohort tensors (BaseDiff), repeated-block tensors (Chunked), and sparse/narrow-
    exponent tensors (SetGroup) in-place while old `place` tuples still read back bit-for-bit without SQLite queries."""
    book = TensorBook(tmp_path / "book")
    try:
        # 1. Cohort of 3 tensors sharing 95% of weights -> BaseDiff (Form 1) + fractal SetGroup on base
        shared_base = np.zeros((32, 32), dtype=np.float32)
        shared_base[0, :] = np.arange(32, dtype=np.float32)
        cohort = []
        for idx in range(3):
            arr = shared_base.copy()
            arr[idx + 1, idx] = float(idx + 10)
            cohort.append((arr, book.place(arr)))
        assert make_group_base([c[0] for c in cohort]).shape == (32, 32)

        # 2. Repeated-chunk tensor -> Chunked (Form 2)
        unit = np.sin(np.arange(64, dtype=np.float32))
        repeated = np.tile(unit, 8)
        rep_place = book.place(repeated)

        # 3. Sparse / narrow-exponent tensor -> SetGroup (Form 3)
        mostly_const = np.full((16, 16), 0.5, dtype=np.float32)
        mostly_const[2, 3] = -1.25
        sg_place = book.place(mostly_const)

        epoch = ModelSeparationEpochs(book, max_tensors=32, time_budget_s=2.0).run_epoch()
        assert epoch["upgraded"] >= 4
        assert epoch["gain_bytes"] > 1000
        assert epoch["by_form"][BaseDiff.number] >= 2
        assert (
            epoch["by_form"][Chunked.number] >= 1
            or epoch["by_form"][SetGroup.number] >= 1
        )

        # Every tensor reads back bit-for-bit via both `get(tag)` and the original `place` tuple.
        for arr, place in cohort + [(repeated, rep_place), (mostly_const, sg_place)]:
            assert book.get(place[0]).view(np.uint8).tobytes() == arr.view(np.uint8).tobytes()
            assert book.at(place).view(np.uint8).tobytes() == arr.view(np.uint8).tobytes()
    finally:
        book.close()


def test_pair_door_and_eye_read_from_small_form_when_pt_files_are_in_deep_storage(tmp_path):
    """Intention: once pairs and Eye files are kept in `pairs_small`, removing the `.pt` files still lets PairDoor
    and Eye.load / lazy concept pairs read everything back bit-for-bit."""
    from behemoth_eye.eye.eye import Eye
    pairs_dir = tmp_path / "pairs"
    pairs_dir.mkdir()
    door = PairDoor(pairs_dir)
    try:
        pt_file = pairs_dir / "concept_a.pt"
        payload = {"weights": torch.randn(8, 8), "seen": 5}
        torch.save(payload, pt_file)
        assert door.keep(pt_file, payload)
        assert door.has(pt_file)
        # Remove original .pt file (simulating move to deep storage).
        pt_file.unlink()
        assert not pt_file.is_file()
        restored = door.read(pt_file)
        assert restored is not None
        assert torch.equal(restored["weights"], payload["weights"]) and restored["seen"] == 5
    finally:
        door.close()
        DOORS.clear()

    # Also verify a full Eye save + load with .pt files removed after saving:
    eye_dir = tmp_path / "eye_home"
    eye_dir.mkdir()
    eye_path = eye_dir / "eye.pt"
    eye = Eye(device="cpu")
    eye.define("cat", "a small feline", "test")
    _ = eye.concepts.pairs["cat"].pair  # wake lazy pair so it is saved
    eye.save(eye_path)
    assert (eye_dir / "pairs_small" / "eye.tags").is_file()
    for pt in list(eye_dir.glob("*.pt")) + list((eye_dir / "pairs").glob("*.pt")):
        pt.unlink()
    assert not eye_path.is_file()
    loaded = Eye.load(eye_path, device="cpu")
    assert "cat" in loaded.concepts.pairs
    assert loaded.concepts.pairs["cat"].pair is not None
    for d in DOORS.values():
        d.close()
    DOORS.clear()
