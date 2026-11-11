# WARP2/projects/behemoth_eye/eye/tests/test_company_is_read_once_for_all.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_company_is_read_once_for_all.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/relations/book.py (RelationBook.strongest, relation), eye/hierarchy/hierarchy.py (company).
#  Description:
#    A part's company is ordered by how strongly each name is tied to the part's names, read once for all from the
#    relation table: the same order and the same strengths as asking `relation` for every two; a name that shares no
#    look counts 0; and `relation` reads one entry of the load order, the same as the whole table gave. Fails on the
#    old code (RelationBook.strongest did not exist).
#  User intention (Andrew, 2026-11-08 23:10: "Where's the warp in the eye at the moment?"): the runner had sat 90
#    minutes in try_eye_on_tasks, inside hierarchy.company asking relation() pair by pair (BUILD_LOG 1465).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.hierarchy import Hierarchy  # noqa: E402
from behemoth_eye.eye.relations import RelationBook  # noqa: E402


def _book() -> RelationBook:
    """Intention: heat (hot, warm | cold, icy) and colour (blue, navy | orange), as test_hierarchy.py builds it."""
    torch.manual_seed(0)
    book = RelationBook()

    def r():
        """Intention: one look's strengths."""
        return torch.rand(20) * 2 - 1
    for _ in range(100):
        hot, blue = r(), r()

        def n():
            """Intention: a little noise."""
            return r() * 0.25
        book.saw({"hot": hot, "warm": (hot + n()).clamp(-1, 1), "cold": (-hot + n()).clamp(-1, 1),
                  "icy": (-hot + n()).clamp(-1, 1), "blue": blue, "navy": (blue + n()).clamp(-1, 1),
                  "orange": (-blue + n()).clamp(-1, 1)})
    return book


def _pairwise(book, names, others) -> dict:
    """Intention: the old way - every two asked of `relation`, the largest kept."""
    return {m: max([abs(book.relation(n, m).get("value", 0.0)) for n in names] or [0.0]) for m in others}


def test_strongest_is_the_same_as_asking_every_two():
    book = _book()
    names, others = ["hot", "blue"], ["warm", "cold", "icy", "navy", "orange", "never seen"]
    got = book.strongest(names, others)
    want = _pairwise(book, names, others)
    assert set(got) == set(others) and got["never seen"] == 0.0
    assert all(abs(got[m] - want[m]) < 1e-6 for m in others)


def test_company_keeps_its_order():
    book = _book()
    h = Hierarchy("concepts")
    h.update(book, _Deps())
    company = h.company(["hot"], book)
    assert company and company[0] == "warm"


def test_relation_reads_one_entry_of_the_load_order():
    book = _book()
    book.order.saw({"hot": 0.1, "warm": 0.5, "cold": 0.9})
    whole = book.order.of()
    for a, b in (("hot", "warm"), ("warm", "cold"), ("cold", "hot")):
        said = book.relation(a, b)
        assert "first" in said
        assert abs(said["first"] - float(whole[book.order.index[a], book.order.index[b]])) < 1e-6


class _Deps:
    """Intention: what fired on what, as test_hierarchy.py gives it."""
    weights = {**{("-", p): 3.0 for p in ("hot", "warm", "cold", "icy", "blue", "navy", "orange")},
               ("heat", "hot"): 5.0, ("heat", "warm"): 4.0, ("chill", "cold"): 4.0, ("chill", "icy"): 4.0}
