# WARP2/projects/behemoth_eye/eye/held_small/tests/test_a_pair_held_small_reads_back_the_same.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/tests/test_a_pair_held_small_reads_back_the_same.py
#  Used by   : pytest (light: small tensors on the processor, no Eye loaded).
#  Uses      : eye/held_small (TensorBook, Forms, PairForm, parts, HeldSmall).
#  Description:
#    Proves the Eye's pairs held small: a tensor shared by two pairs is kept
#    once; a pair reads back bit for bit (parameters stay parameters, NaN and
#    -0.0 keep their bits); a changed value is caught by the compare; the
#    whole folder is held beside the pair files, which are not touched; and a
#    new form can be added and used without touching what is already kept.
#  User intention (Andrew, 2026-11-11): the models "As dehydrated tokens ...
#    In the same way and function"; "yes and get something in for when the
#    other part is done". BUILD_LOG 1535.
# ============================================================================
"""The Eye's pairs held small read back the same, keep shared tensors once, and take new forms."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.book import TensorBook, tag_of  # noqa: E402
from behemoth_eye.eye.held_small.pair_form import PairForm  # noqa: E402
from behemoth_eye.eye.held_small.same import parts  # noqa: E402
from behemoth_eye.eye.held_small.whole import HeldSmall  # noqa: E402


class Net:
    """Intention: a stand-in for a pair's own object - it carries tensors inside itself."""

    def __init__(self, shared) -> None:
        self.weight = torch.nn.Parameter(torch.randn(4, 3))
        self.frozen = torch.nn.Parameter(shared.clone(), requires_grad=False)
        self.batches = 7


def a_pair(shared):
    """Intention: what a saved pair looks like - names, numbers, lists, objects and tensors together."""
    odd = torch.tensor([float("nan"), -0.0, 0.0, float("inf")])
    return {"name": "s5", "normal": Net(shared), "inverse": Net(shared), "classes": ["a", "b"],
            "set_aside": [(torch.arange(6, dtype=torch.int64).reshape(2, 3), 1)], "odd": odd, "seen": 12, "rate": 0.25}


def test_a_tensor_two_pairs_share_is_kept_once_and_both_read_back_the_same(tmp_path):
    book = TensorBook(tmp_path / "book")
    form = PairForm(book)
    shared = torch.randn(8, 8)
    first, second = a_pair(shared), a_pair(shared)
    kept_first, kept_second = form.small(first), form.small(second)
    assert book.index.execute("SELECT COUNT(*) FROM tensor WHERE tag = ?", (tag_of(shared.numpy()),)).fetchone()[0] == 1
    assert book.kept_again >= 3  # the shared tensor came four times and was written once
    assert parts(first, form.back(kept_first)) == ""
    assert parts(second, form.back(kept_second)) == ""
    back = form.back(kept_first)
    assert isinstance(back["normal"].weight, torch.nn.Parameter) and back["normal"].weight.requires_grad
    assert not back["normal"].frozen.requires_grad
    assert back["odd"].numpy().tobytes() == first["odd"].numpy().tobytes()
    book.close()


def test_a_changed_value_is_caught(tmp_path):
    book = TensorBook(tmp_path / "book")
    form = PairForm(book)
    pair = a_pair(torch.randn(2, 2))
    back = form.back(form.small(pair))
    with torch.no_grad():
        back["inverse"].weight[0, 0] += 1
    assert "inverse" in parts(pair, back)
    book.close()


def test_the_book_is_still_there_when_opened_again(tmp_path):
    book = TensorBook(tmp_path / "book")
    values = np.arange(12, dtype=np.float32).reshape(3, 4)
    tag = book.put(values)
    book.close()
    again = TensorBook(tmp_path / "book")
    assert again.get(tag).tobytes() == values.tobytes() and again.get(tag).shape == (3, 4)
    assert again.put(values) == tag and again.kept_new == 0
    again.close()


def test_a_new_form_joins_without_touching_what_is_kept(tmp_path):
    class OnABase:
        """Intention: a tensor as a base plus its exact difference - the kind of form the next part brings."""
        number = 1

        def pack(self, values, needs):
            return (values.view(np.uint32) ^ needs[0].view(np.uint32)).tobytes()

        def unpack(self, kept, dtype, shape, needs):
            return (np.frombuffer(kept, dtype=np.uint32).reshape(shape) ^ needs[0].view(np.uint32)).view(dtype).copy()

    book = TensorBook(tmp_path / "book")
    base = np.random.rand(5, 5).astype(np.float32)
    near = base.copy()
    near[2, 2] += 1
    base_tag = book.put(base)
    book.forms.add(OnABase())
    near_tag = book.put(near, form=1, needs=(base_tag,))
    assert book.get(near_tag).tobytes() == near.tobytes()
    assert book.get(base_tag).tobytes() == base.tobytes()
    book.close()


def test_the_whole_folder_is_held_beside_the_pair_files_and_they_are_not_touched(tmp_path):
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    shared = torch.randn(256, 256)
    for name in ("one", "two", "three"):
        torch.save({"name": name, "shared": shared, "own": torch.randn(3)}, pairs / f"{name}.pt")
    before = {p.name: p.read_bytes() for p in pairs.iterdir()}
    said = []
    found = HeldSmall(pairs, tmp_path / "pairs_small", read=lambda p: torch.load(p, weights_only=False),
                      say=lambda *a, **k: said.append(a[0])).hold()
    assert found["pairs"] == 3 and found["same"] == 3 and not found["parted"] and not found["unread"]
    assert found["tensors_kept"] == 4  # the shared one once, and each pair's own
    assert {p.name: p.read_bytes() for p in pairs.iterdir()} == before
    assert (tmp_path / "pairs_small" / "held.json").exists() and said
    assert found["book_bytes"] < found["file_bytes"]


def test_a_tensor_of_no_dimensions_reads_back_with_none(tmp_path):
    """BUILD_LOG 1537: 7 of the Eye's 2,374 pairs carry an optimizer step of no dimensions; it came back with one."""
    book = TensorBook(tmp_path / "book")
    form = PairForm(book)
    pair = {"step": torch.tensor(5.0), "count": torch.tensor(3)}
    back = form.back(form.small(pair))
    assert back["step"].shape == torch.Size([]) and parts(pair, back) == ""
    book.close()


def test_reading_a_pair_back_does_not_go_to_the_index_on_disk_for_each_tensor(tmp_path):
    """BUILD_LOG 1539: one look-up on disk per tensor was most of the load time; the index is read once."""
    book = TensorBook(tmp_path / "book")
    form = PairForm(book)
    kept = form.small({"many": [torch.randn(3) for _ in range(50)]})
    book.close()
    again = TensorBook(tmp_path / "book")
    asked = []
    again.index.set_trace_callback(asked.append)
    back = PairForm(again).back(kept)
    assert len(back["many"]) == 50 and len([q for q in asked if q.lstrip().upper().startswith("SELECT")]) == 1
    again.close()
