# WARP3/warp2/work/side/tests/test_eye_step.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_eye_step.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/eye.py (EyeStep), projects/behemoth_eye/eye/
#              warp_eye.py (EyeBook, WarpEye); torch.
#  Description:
#    The WARP training its Eye, checked by running the step: what parts were
#    taught is trained by tensegrity and let go, the everything part's kept
#    examples teach the master, growth is tried, the Eye is saved under the
#    state folder, and the Action Centre is told.
#  User intention (Andrew, 2026-09-19): "The eye will be trained by the
#    warp".
# ============================================================================
from __future__ import annotations

import torch

from warp2.work.side.eye import EyeStep


class _Shared:
    """Intention: the little a side step reads — its folders — and a thread that remembers what it was told."""

    def __init__(self, root, state) -> None:
        self.root, self.state, self.told = root, state, []

    def tell(self, said: str, **fields) -> None:
        self.told.append(said)


def test_the_warp_trains_its_eye_and_saves_it(tmp_path):
    from projects.behemoth_eye.eye.warp_eye import EyeBook, WarpEye
    from projects.behemoth_eye.pairs.fronts import VECTOR
    state = tmp_path / "state"
    book = EyeBook(state)
    g = torch.Generator().manual_seed(0)
    book.learn("decide: test", torch.randn(4, 256, generator=g), ["yes", "no", "yes", "no"],
               ["yes", "no"], VECTOR)
    shared = _Shared(tmp_path, state)
    said = EyeStep(shared)()
    trained = {d.get("part") for d in said["parts"]}
    assert {"decide: test", "everything: vector"} <= trained
    # Intention: the master takes what fits the turn and the rest keep their
    # place (#128) — over turns the set empties, and a turn is bounded.
    left = len(book.warp.pending.get("everything: vector", []))
    assert left < 4
    while "everything: vector" in book.warp.pending:
        before = len(book.warp.pending["everything: vector"])
        book.warp.train_pending(made=1, limit=1, seconds=0.001)
        assert len(book.warp.pending.get("everything: vector", [])) < before
    # Intention: the map decides which decisions stay in the set (#113).
    assert len(book.warp.pending.get("decide: test", [])) <= 4
    # Intention (2026-11-22): the Eye is kept only in its book since 2026-11-21, so it is read back from there.
    from behemoth_eye.eye.held_small.door import read_home
    assert read_home(state / "models" / "eye" / "eye.pt") is not None
    assert shared.told and shared.told[0].startswith("Eye:")
    WarpEye.forget(state)
    assert "decide: test: yes" in EyeBook(state).warp.eye.concepts.pairs
