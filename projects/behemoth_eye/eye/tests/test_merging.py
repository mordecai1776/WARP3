# WARP3/projects/behemoth_eye/eye/tests/test_merging.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_merging.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/relations/ (RelationBook, Order,
#              space.py ConceptSpace), eye/growth/close.py (close_gaps,
#              merge_close), eye/growth/meta.py (moved), the Eye; numpy, torch.
#  Description:
#    The conceptual space and its scale: the real concepts set how close two
#    different things can be; a found model closer than that to another is
#    one concept held twice and merges into it, in what it does, weighted by
#    competence; a group is far enough to be a concept of its own only at
#    the real concepts' spacing; the firing order, counted by strength, says
#    which names sit at the same stage; the outside stack's share is moved
#    within 0..1.
#  User intention (Andrew, 2026-09-26): "when two models are to close
#    together the merge into one." "the hidden concepts are things that are
#    as far away from each other as normal concepts usually are down to the
#    minim the real ones are. Their order of firing in activation when
#    accounting for strengthen of concepts."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.growth.close import close_gaps, merge_close  # noqa: E402
from behemoth_eye.eye.growth.meta import moved  # noqa: E402
from behemoth_eye.eye.relations import Order, RelationBook  # noqa: E402
from behemoth_eye.eye.relations.space import ConceptSpace  # noqa: E402


def _book() -> RelationBook:
    """Intention: two real concepts that are different things, a found copy of one, and an unrelated found one."""
    torch.manual_seed(0)
    book = RelationBook()

    def r():
        return torch.rand(20) * 2 - 1
    for _ in range(80):
        hot, wet = r(), r()
        book.saw({"hot": hot, "wet": (0.6 * hot + 0.4 * wet).clamp(-1, 1),
                  "hidden 1": (hot + r() * 0.05).clamp(-1, 1), "hidden 2": r()})
    return book


KINDS = {"hot": "concept", "wet": "concept", "hidden 1": "hidden", "hidden 2": "hidden"}


def test_the_real_concepts_set_the_scale_and_a_copy_is_too_close():
    space = ConceptSpace(_book(), KINDS)
    scale = space.closest_real()
    close = space.too_close()
    assert scale is not None and 0.0 < scale < 2.0
    assert [(a, b) for a, b, _d in close] == [("hot", "hidden 1")]
    print(f"\n  [OK] the closest two real concepts are {scale:.2f} apart; hidden 1 is {close[0][2]:.2f} from hot")


def test_a_group_is_a_concept_of_its_own_only_at_the_real_spacing():
    space = ConceptSpace(_book(), KINDS)
    assert space.apart({"hidden 2": 1.0}, {"hot": 1.0})["enough"] is True
    assert space.apart({"hidden 1": 1.0}, {"hot": 1.0})["enough"] is False
    assert ConceptSpace(_book(), {n: "hidden" for n in KINDS}).apart({"hot": 1.0}, {"wet": 1.0})["enough"] is None
    print("\n  [OK] far enough: a group of its own; a copy is not; with no real concepts, no scale to judge by")


def test_the_firing_order_counted_by_strength_puts_names_at_their_stage():
    order = Order()
    for _ in range(3):
        order.saw({"a": 0, "b": 0, "c": 1, "d": 1, "e": 2}, strength={"a": .9, "b": .8, "c": .7, "d": .9, "e": .5})
    stages = order.stages()
    i = order.index
    assert float(stages[i["a"], i["b"]]) > 0.9 and float(stages[i["c"], i["d"]]) > 0.9
    assert float(stages[i["a"], i["e"]]) < 0.0
    weak = Order()
    weak.saw({"a": 0, "b": 1}, strength={"a": 0.1, "b": 0.1})
    assert abs(float(weak.both[0, 1]) - 0.01) < 1e-6, "weak firing counts little"
    print("\n  [OK] a,b and c,d share a stage; a and e do not; weak firing counts little")


def test_the_outside_share_moves_inside_its_room():
    assert moved("outside", 0.0, "raise", 1.0) == 0.5
    assert moved("outside", 0.5, "lower", 1.0) == 0.25
    assert moved("outside", 0.0, "lower", 1.0) == 0.0
    print("\n  [OK] the outside share starts at nothing and moves inside 0..1")


def _picture(eye, rng, level):
    data = np.clip(rng.normal(level, 30, (3, 24, 24)), 0, 255).astype(np.uint8)
    return eye.heads.take("picture", data, Metadata("picture"))


def test_a_found_copy_merges_into_the_real_concept_in_what_it_does():
    eye = Eye(slots=4, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    eye.define("dark", "little light", "Andrew")
    copy = eye.concepts.add_hidden(["piece 1"])
    eye.concept_activation.join(copy.name)
    rng = np.random.default_rng(0)
    for _ in range(25):
        for name in ("bright", copy.name):
            eye.teach(name, _picture(eye, rng, 210), True)
            eye.teach(name, _picture(eye, rng, 40), False)
        eye.teach("dark", _picture(eye, rng, 40), True)
        eye.teach("dark", _picture(eye, rng, 210), False)
    torch.manual_seed(1)
    for _ in range(60):
        light = torch.rand(20) * 2 - 1
        eye.concept_relations.saw({"bright": light, "dark": (-0.5 * light + 0.5 * (torch.rand(20) * 2 - 1)).clamp(-1, 1),
                                   copy.name: (light + (torch.rand(20) * 2 - 1) * 0.05).clamp(-1, 1)})
    gaps = close_gaps(eye)
    assert [g["names"] for g in gaps] == [[copy.name, "bright"]]
    from behemoth_eye.eye.growth.gaps import find_gaps
    assert any(g["kind"] == "close" for g in find_gaps(eye)), "growth sees it every round"
    said = merge_close(eye, copy.name, "bright")
    assert copy.name not in eye.concepts.pairs and eye.named(copy.name) == "bright"
    assert said["examples"] > 0
    strengths, _ = eye.readings(_picture(eye, rng, 215), ["bright"])
    assert strengths["bright"] > 0.0, "the kept concept still knows what it is"
    print(f"\n  [OK] {copy.name} was bright held twice: merged in {said['steps']} step(s) on "
          f"{said['examples']} held-back examples; its name now leads to bright")


def test_all_eye_networks_always_trying_to_merge_into_one_while_keeping_concept_networks():
    """All hidden/synthetic networks continuously seek to merge into one,
    while distinct real concepts strictly keep their own networks.
    User intention (Andrew, 2026-09-27):
    'also make sure all eye networks are always trying to murge into one. but always keep networks for each concept'
    """
    eye = Eye(slots=4, device="cpu")
    eye.define("cat", "feline", "Andrew")
    eye.define("dog", "canine", "Andrew")
    h1 = eye.concepts.add_hidden(["sub_cat_1"])
    h2 = eye.concepts.add_hidden(["sub_dog_1"])
    eye.concept_activation.join(h1.name)
    eye.concept_activation.join(h2.name)

    from behemoth_eye.eye.growth.gaps import find_gaps
    gaps = find_gaps(eye)

    # 1. Every non-concept network is actively trying to merge
    merge_gaps = [g for g in gaps if g["kind"] in ("merge", "close")]
    sources = {g["names"][0] for g in merge_gaps}
    assert h1.name in sources or h2.name in sources

    # 2. Distinct real concepts MUST NEVER be merged away
    for g in merge_gaps:
        src, tgt = g["names"][0], g["names"][1]
        assert not (src in ("cat", "dog") and tgt in ("cat", "dog") and src != tgt)

    # 3. Real concepts are preserved and retain their networks
    assert "cat" in eye.concepts.pairs
    assert "dog" in eye.concepts.pairs
    from behemoth_eye.eye.growth.retire import retire
    retire(eye, "cat")
    # Invariant: retire refuses to delete real concept networks
    assert "cat" in eye.concepts.pairs
