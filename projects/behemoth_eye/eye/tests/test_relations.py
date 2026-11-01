# WARP2/projects/behemoth_eye/eye/tests/test_relations.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_relations.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/relations/ (RelationBook, readings,
#              mix), eye/need_rule.py, eye/pace.py, the Eye; numpy, torch.
#  Description:
#    The relations, checked on made strengths where the answer is known
#    (warm is a synonym of hot, cold its opposite, blue unrelated,
#    lukewarm a mix), the load order, the gap between what is there and
#    what the Eye has, the proven weighted mix and its opposite, the need
#    rule, and the whole Eye: taught bright and dark, its cascades write
#    them as opposites, and the relations come back from a save.
#  User intention (Andrew, 2026-09-25): "we need to be able to do combined
#    opposites and weighted opposites as well along with synonyms and other
#    differentiations in all sorts of combinations."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.need_rule import Need  # noqa: E402
from behemoth_eye.eye.pace import Pace  # noqa: E402
from behemoth_eye.eye.relations import RelationBook  # noqa: E402


def _book(sets: int = 80, seed: int = 0) -> RelationBook:
    """Intention: a book fed strengths whose relations are known."""
    torch.manual_seed(seed)
    book = RelationBook()

    def r():
        return torch.rand(20) * 2 - 1
    for _ in range(sets):
        hot = r()

        def n():
            return r() * 0.25
        book.saw({"hot": hot, "warm": (hot + n()).clamp(-1, 1), "cold": (-hot + n()).clamp(-1, 1),
                  "blue": r(), "luke": (0.5 * hot + 0.5 * r()).clamp(-1, 1)})
    return book


def test_synonyms_opposites_and_the_unrelated_are_weights_read_four_ways():
    book = _book()
    warm, cold, blue = (book.relation("hot", n) for n in ("warm", "cold", "blue"))
    assert warm["value"] > 0.5 and warm["synonym"] > warm["opposite"]
    assert cold["value"] < -0.5 and cold["opposite"] > cold["synonym"]
    assert abs(blue["value"]) < 0.1
    assert book.related("hot")[0][0] in ("warm", "cold")
    print(f"\n  [OK] hot~warm {warm['value']:+.2f}, hot~cold {cold['value']:+.2f}, hot~blue {blue['value']:+.2f}")


def test_a_mix_is_proven_on_held_back_looks_and_its_opposite_is_every_part_inverted():
    book = _book()
    found = book.mix("cold")
    assert found and found["parts"].get("hot", 0.0) < -0.8 and found["held"] > 0.8
    assert book.mix("cold", opposite=True)["parts"]["hot"] > 0.8
    print(f"\n  [OK] cold = {found['parts']} (explains {found['held']:.2f} of held-back looks)")


def test_combinations_of_models_are_compared_and_mixed_like_single_ones():
    torch.manual_seed(0)
    book = RelationBook()

    def r():
        return torch.rand(20) * 2 - 1
    for _ in range(80):
        hot, wet = r(), r()

        def n():
            return r() * 0.2
        book.saw({"hot": hot, "wet": wet, "steam": ((hot + wet) / 2 + n()).clamp(-1, 1),
                  "frost": ((-hot + wet) / 2 + n()).clamp(-1, 1), "desert": ((hot - wet) / 2 + n()).clamp(-1, 1)})
    assert book.combined({"hot": 1.0, "wet": 1.0}, "steam")["value"] > 0.9
    assert book.combined("frost", "desert")["value"] < -0.8 and book.combined("frost", "desert")["stands"]
    found = book.mix({"hot": 1.0, "wet": -1.0})
    assert found["parts"]["desert"] > 0.3 and found["parts"]["frost"] < -0.3
    assert book.with_combination({"hot": 1.0, "wet": 1.0})[0][0] == "steam"
    print(f"\n  [OK] hot+wet ~ steam; frost ~ desert {book.combined('frost', 'desert')['value']:+.2f}; "
          f"hot-wet = {found['parts']}")


def test_what_is_there_is_compared_with_what_it_has():
    book = _book()
    torch.manual_seed(9)
    hot = torch.rand(20) * 2 - 1
    same = book.gap_of(["hot", "cold"], torch.stack([hot, -hot]))
    flipped = book.gap_of(["hot", "cold"], torch.stack([hot, hot]))
    assert same < flipped
    print(f"\n  [OK] a look that agrees: gap {same:.2f}; one that says cold is hot: gap {flipped:.2f}")


def test_load_order_comes_from_which_fired_first():
    book = RelationBook()
    for _ in range(3):
        book.saw_order({"tag": 0, "concept": 1, "group": 2})
    book.saw({"tag": torch.tensor([0.5, -0.5]), "concept": torch.tensor([0.4, -0.4])})
    assert book.relation("tag", "concept")["first"] == 1.0
    print("\n  [OK] what fires first loads first")


def test_growth_follows_need_not_a_number():
    going = Pace()
    assert Need.worth(0.1, 1.0, going), "nothing measured yet: the first is tried"
    going.add(5.0, 1.0, 1)
    going.add(5.0, 1.0, 1)
    assert not Need.worth(0.1, 1.0, going) and Need.worth(10.0, 1.0, going)
    assert not Need.worth(0.0, 1.0, None)
    print("\n  [OK] a new thing is grown only while it would learn as fast as what runs")


def _picture(eye, rng, level):
    data = np.clip(rng.normal(level, 30, (3, 24, 24)), 0, 255).astype(np.uint8)
    return eye.heads.take("picture", data, Metadata("picture"))


def test_the_eye_writes_its_cascades_into_its_relations_and_keeps_them(tmp_path):
    eye = Eye(slots=4, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    eye.define("dark", "little light", "Andrew")
    rng = np.random.default_rng(0)
    for _ in range(40):
        eye.teach("bright", _picture(eye, rng, 210), True)
        eye.teach("bright", _picture(eye, rng, 40), False)
        eye.teach("dark", _picture(eye, rng, 40), True)
        eye.teach("dark", _picture(eye, rng, 210), False)
    for level in (210, 40) * 6:
        seen = eye.see(_picture(eye, rng, level))
    assert eye.concept_relations.sets > 0 and 0.0 <= seen.gap <= 1.0
    got = eye.concept_relations.relation("bright", "dark")
    assert got and got["value"] < 0.0, "bright and dark are written as opposites"
    path = tmp_path / "eye.pt"
    eye.save(path)
    back = Eye.load(path, device="cpu")
    assert back.concept_relations.relation("bright", "dark")["value"] == got["value"]
    assert (back.concept_hierarchy.tree is None) == (eye.concept_hierarchy.tree is None)
    print(f"\n  [OK] the Eye's cascades wrote bright~dark {got['value']:+.2f}; kept through a save")
