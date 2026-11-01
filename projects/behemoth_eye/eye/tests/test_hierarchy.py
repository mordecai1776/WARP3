# WARP2/projects/behemoth_eye/eye/tests/test_hierarchy.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_hierarchy.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/hierarchy/ (Hierarchy, split,
#              place, trace, Rebuild), eye/relations/ (RelationBook), the
#              Eye; torch.
#  Description:
#    The hierarchy, checked where the answer is known: two kinds (heat,
#    colour), each with its opposites, are cut by kind first and then by
#    side, with the opposites apart; groups keep who they are across a
#    rebuild; a token that fires with everything stays at the top and a
#    token of one thing goes down to it, with no list of words; influence
#    traces back to the tokens; the tree is built again by need; and a part
#    is given its group in the master.
#  User intention (Andrew, 2026-09-25): "We should probably build in a true
#    hierarchy system into the eye ... that way we can try to map out
#    opposite concepts as well. We need something that will naturally arise
#    with training."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.hierarchy import Hierarchy, Rebuild, place, split  # noqa: E402
from behemoth_eye.eye.relations import RelationBook  # noqa: E402


def _book(seed: int = 0) -> RelationBook:
    """Intention: two kinds, each with an opposite — heat (hot, warm | cold, icy) and colour (blue, navy | orange)."""
    torch.manual_seed(seed)
    book = RelationBook()

    def r():
        return torch.rand(20) * 2 - 1
    for _ in range(100):
        hot, blue = r(), r()

        def n():
            return r() * 0.25
        book.saw({"hot": hot, "warm": (hot + n()).clamp(-1, 1), "cold": (-hot + n()).clamp(-1, 1),
                  "icy": (-hot + n()).clamp(-1, 1), "blue": blue, "navy": (blue + n()).clamp(-1, 1),
                  "orange": (-blue + n()).clamp(-1, 1)})
    return book


class _Deps:
    """Intention: what fired on what — a hub token under everything, a token of heat, a token of cold."""
    weights = {**{("-", p): 3.0 for p in ("hot", "warm", "cold", "icy", "blue", "navy", "orange")},
               ("heat", "hot"): 5.0, ("heat", "warm"): 4.0, ("chill", "cold"): 4.0, ("chill", "icy"): 4.0}


def _groups(tree) -> list:
    return [sorted(n.members) for n in tree.walk()]


def test_kinds_are_cut_first_then_opposites_go_to_opposite_sides():
    h = Hierarchy("concepts")
    assert h.update(_book(), _Deps())
    root = h.tree
    assert root.cut == "kinds"
    assert sorted(["hot", "warm", "cold", "icy"]) in _groups(root)
    heat = next(n for n in root.walk() if sorted(n.members) == sorted(["hot", "warm", "cold", "icy"]))
    assert heat.cut == "sides" and heat.between < 0.0, "heat's two sides are opposites"
    assert sorted(["hot", "warm"]) in [sorted(s.members) for s in heat.sides]
    print(f"\n  [OK] kinds, then sides: heat splits hot,warm | cold,icy with between {heat.between:+.2f}")


def test_a_token_that_fires_with_everything_stays_at_the_top_and_one_of_one_thing_goes_down():
    h = Hierarchy("concepts")
    h.update(_book(), _Deps())
    assert h.placed["-"] == h.tree.uid
    heat_side = h.group_of(["hot", "warm"])
    assert h.placed["heat"] == heat_side.uid and h.placed["chill"] == h.group_of(["cold", "icy"]).uid
    print("\n  [OK] '-' stays at the top by its spread; 'heat' and 'chill' find their own sides — no word list")


def test_groups_keep_who_they_are_and_the_tree_is_rebuilt_by_need():
    book = _book()
    h = Hierarchy("concepts")
    h.update(book, _Deps())
    before = {tuple(sorted(n.members)): n.uid for n in h.tree.walk()}
    h.tree.sides[0].pair = "hidden 7"
    assert not h.update(book, _Deps()), "nothing new: not due"
    rebuild = Rebuild()
    rebuild.done(100, 0.0)
    assert not rebuild.due(150) and rebuild.due(200), "a steady tree waits until its evidence doubles"
    rebuild.done(100, 0.5)
    assert rebuild.due(150), "a settling tree is built again sooner"
    h.rebuild = Rebuild()
    assert h.update(book, _Deps())
    after = {tuple(sorted(n.members)): n.uid for n in h.tree.walk()}
    assert before == after and h.tree.sides[0].pair == "hidden 7"
    print("\n  [OK] every group kept its uid and pair across a rebuild")


def test_a_part_is_given_its_group_and_influence_traces_back_to_the_tokens():
    book = _book()
    h = Hierarchy("concepts")
    h.update(book, _Deps())
    company = h.company(["hot"], book)
    assert company and company[0] == "warm"
    traced = h.trace("icy", _Deps(), book.order)
    assert [f["name"] for f in traced["from"]] == ["chill"]
    print(f"\n  [OK] hot brings {company}; icy was built from {[f['name'] for f in traced['from']]}")


def test_a_group_with_no_structure_is_not_cut():
    side, gain = split(torch.zeros(4, 4))
    assert gain == 0.0 and bool((side > 0).all())
    print("\n  [OK] nothing to cut, nothing cut")


def test_placing_needs_nothing_but_what_fired():
    h = Hierarchy("concepts")
    h.update(_book(), _Deps())
    assert place(h.tree, {}) == {}
    print("\n  [OK] no firing, no places")
