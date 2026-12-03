# WARP3/projects/behemoth_eye/eye/tests/test_the_action_sides_relations_hold_only_its_own.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_action_sides_relations_hold_only_its_own.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/relations/book.py (RelationBook.only), relations/order.py (Order.block),
#              eye/eye.py (Eye), eye/keeping.py (load).
#  Description:
#    BUILD_LOG 2292. Between BUILD_LOG 2253 and 2279 the action side's relations grew a row and a column for every
#    concept (about 4,700) - 8 tables of 86 MB in every open Eye, measured in the runner. Checks: a relation book
#    told to hold only some names lets the others go and keeps every relation among the kept names exactly; a
#    loaded Eye's action-side relations hold only its action-side networks.
#  User intention (Andrew, 2026-11-26 20:36): "the ram use should be adaptive ... it should not ever have to paws
#    for ram".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.relations.book import RelationBook  # noqa: E402


def _seen(book: RelationBook) -> None:
    """Intention: a few looks at three names, and an order among them."""
    gen = torch.Generator().manual_seed(0)
    for _ in range(6):
        book.saw({n: torch.rand(1, generator=gen) * 2 - 1 for n in ("say", "draw", "a concept")})
        book.saw({n: torch.rand(1, generator=gen) * 2 - 1 for n in ("say", "draw", "a concept")}, own=True)
    book.saw_order({"say": 0, "a concept": 1, "draw": 2})


def test_a_book_told_to_hold_only_some_names_keeps_their_relations_exactly():
    book = RelationBook()
    _seen(book)
    before = book.relation("say", "draw")
    order_before = book.order.block(["say", "draw"]).before.clone()
    assert book.only(["say", "draw", "never seen"]) == ["a concept"]
    assert book.train.names == ["say", "draw"] and book.order.names == ["say", "draw"]
    assert all(m.shape == (2, 2) for m in book.train.pairwise.values())
    assert book.relation("say", "draw") == before
    assert torch.equal(book.order.before, order_before)
    assert book.only(["say", "draw"]) == []                       # nothing more to let go


def test_a_loaded_eyes_action_relations_hold_only_its_action_side(tmp_path):
    eye = Eye(slots=4, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    eye.need_action("say", ["it", "not it"])
    eye.need_action("draw", ["it"])
    eye.action_relations.saw({"say": torch.tensor([0.5]), "draw": torch.tensor([-0.5]), "bright": torch.tensor([0.9])})
    assert "bright" in eye.action_relations.train.names
    eye.save(tmp_path / "eye.pt")
    back = Eye.load(tmp_path / "eye.pt", device="cpu")
    assert set(back.action_relations.train.names) == {"say", "draw"}
