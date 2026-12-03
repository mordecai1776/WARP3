# WARP3/projects/behemoth_eye/eye/tests/test_eye.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_eye.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (Eye and its parts); numpy, torch.
#  Description:
#    The main unit, checked by running it: every network is a pair of pop
#    networks; a taught concept fires on what it is and not on what it is
#    not, tags the place, and the next cycle looks at the smaller parts; a
#    pair fires once per cascade and the loop ends when the activation layer
#    no longer activates; people tag hidden places; the prime space competes
#    proportionally and settles across continual input; hidden concepts
#    arise from what nothing explained; a token given with no concept becomes
#    a synthetic pair until defined; the master leads into the action
#    system, which acts by need; dependencies form units.
#  User intention (Andrew, 2026-09-19):
#    "ok I think we can get the main thing built."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.activation import REST  # noqa: E402
from behemoth_eye.eye.dependencies import Dependencies  # noqa: E402
from behemoth_eye.eye.hidden_finder import HiddenFinder  # noqa: E402
from behemoth_eye.eye.prime_space import PrimeSpace  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH, identity  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402


def _picture(eye, rng, level):
    data = np.clip(rng.normal(level, 30, (3, 24, 24)), 0, 255).astype(np.uint8)
    return eye.heads.take("picture", data, Metadata("picture"))


@pytest.fixture(scope="module")
def taught():
    eye = Eye(slots=8, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    rng = np.random.default_rng(0)
    for _ in range(60):
        eye.teach("bright", _picture(eye, rng, 200), True)
        eye.teach("bright", _picture(eye, rng, 50), False)
    return eye, rng


def test_every_network_in_the_eye_is_a_pair_of_pop_networks(taught):
    eye, rng = taught
    eye.need_action("say", ["bright", "dark"])
    eye.see(_picture(eye, rng, 200))
    pairs = ([c.pair for c in eye.concepts.pairs.values()]
             + [a.pair for a in eye.actions.pairs.values()]
             + [eye.master.pair]
             + [a.pair for a in eye.adapters.pairs.values()])
    assert pairs and all(isinstance(p, PopPair) for p in pairs)
    # Intention: activation is no longer a layer network; each pair has its own detached node.
    store = eye.activation_nodes
    assert all(n in store.at for n in eye.concept_activation.own + eye.action_activation.own)
    assert all(p.normal is not p.inverse for p in pairs)


def test_a_taught_concept_fires_on_what_it_is_and_tags_the_place(taught):
    eye, rng = taught
    bright = eye.see(_picture(eye, rng, 210))
    dark = eye.see(_picture(eye, rng, 40))
    assert "bright" in bright.cycles[0]["fired"]
    assert any(t["name"] == "bright" and t["side"] == "data" for t in bright.tags)
    assert not any(t["name"] == "bright" for t in dark.tags)


def test_the_next_cycle_looks_at_the_smaller_parts_and_a_pair_fires_once(taught):
    eye, rng = taught
    seen = eye.see(_picture(eye, rng, 210))
    first = seen.cycles[0]["looks"]
    assert seen.looks > first, "the fired looks' smaller parts were looked at"
    fired = [name for c in seen.cycles for name in c["fired"]]
    assert len(fired) == len(set(fired))


def test_a_person_can_tag_the_hidden_place_before_a_sentence():
    eye = Eye(slots=4, device="cpu")
    data, meta = eye.heads.readers["text"].read("went home early")
    taken = eye.heads.take("text", data, meta)
    seen = eye.see(taken, person_tags=[("I", "data", (-0.5,), (1.0,), 1.0, "Andrew")])
    mine = [t for t in seen.tags if t["name"] == "I"]
    assert mine and mine[0]["hidden"] and mine[0]["by"] == "Andrew"


def test_the_prime_space_shares_proportionally_and_settles_by_evidence():
    space = PrimeSpace(8)
    a, b = identity("a"), identity("b")
    written, energy, concentration = space.written([("a", a, 3.0), ("b", b, 1.0)])
    assert energy == 4.0 and abs(concentration - (0.75 ** 2 + 0.25 ** 2)) < 1e-6
    assert torch.allclose(written.sum(dim=0), 0.75 * a + 0.25 * b, atol=1e-6)
    space.settle([("a", a, 3.0)])
    space.settle([("b", b, 1.0)])
    assert torch.allclose(space.settled.sum(dim=0), 0.75 * a + 0.25 * b, atol=1e-6)
    assert torch.allclose(space.position("a").sum(), torch.tensor(1.0))


def test_hidden_concepts_arise_only_from_what_comes_back():
    finder = HiddenFinder()
    rng = torch.Generator().manual_seed(0)
    thing = torch.randn(2 * SPACE_WIDTH, generator=rng)
    noise = lambda n: torch.randn(n, 2 * SPACE_WIDTH, generator=rng)  # noqa: E731
    first = torch.cat([thing + 0.1 * noise(3), noise(5)])
    assert finder.offer("one", first) == []
    second = torch.cat([thing + 0.1 * noise(3), noise(5)])
    ready = finder.offer("two", second)
    assert len(ready) == 1 and ready[0].pieces() == ["one", "two"]


def test_the_eye_makes_hidden_pairs_from_the_data_and_a_person_can_name_them():
    eye = Eye(slots=4, device="cpu")
    data, meta = eye.heads.readers["text"].read("the same thing again")
    taken = eye.heads.take("text", data, meta)
    made = eye.see(taken).made + eye.see(taken).made
    assert made and all(eye.concepts.pairs[n].kind == "hidden" for n in made)
    named = eye.name_hidden(made[0], "repeat", "what comes back", "Andrew")
    assert named.kind == "hidden" and named.definition == "what comes back"
    assert "repeat" in eye.concept_activation.own and "repeat" in eye.activation_nodes.at


def test_the_master_leads_into_actions_made_by_need(taught):
    eye, rng = taught
    done = []
    eye.need_action("point", ["here", "there"], effect=lambda c, s: done.append(c) or c)
    seen = eye.see(_picture(eye, rng, 200))
    assert seen.master.shape == (SPACE_WIDTH,) and float(seen.master.abs().max()) <= 1.0
    for _ in range(30):
        eye.teach_action("point", seen, "there")
    again = eye.see(_picture(eye, rng, 200))
    steps = [s for s in again.actions if s["action"] == "point"]
    assert steps and steps[0]["choice"] == "there" and done[-1] == "there"
    acted = [s["action"] for s in again.actions]
    assert len(acted) == len(set(acted))


def test_an_action_asked_for_again_gains_choices_and_keeps_its_pair():
    eye = Eye(slots=4, device="cpu")
    first = eye.need_action("say", ["yes"])
    again = eye.need_action("say", ["yes", "no"])
    assert first is again and again.choices == ["yes", "no"]
    assert REST in again.pair.classes


def test_dependency_units_are_the_stronger_than_average_links():
    deps = Dependencies()
    deps.saw("wheel", {"car": 5.0})
    deps.saw("door", {"car": 4.0})
    deps.saw("cloud", {"car": 0.5})
    assert deps.units() == [["car", "door", "wheel"]]


def test_a_token_given_with_no_concept_becomes_a_synthetic_pair_until_defined():
    eye = Eye(slots=4, device="cpu")
    data, meta = eye.heads.readers["text"].read("went home early")
    taken = eye.heads.take("text", data, meta)
    seen = eye.see(taken, person_tags=[("I", "data", (-0.5,), (1.0,), 1.0, "Andrew")])
    assert "I" in seen.made
    pair = eye.concepts.pairs["I"]
    assert pair.kind == "synthetic" and pair.defined_by == "Andrew"
    assert "I" in eye.concept_activation.own and "I" in eye.activation_nodes.at
    again = eye.see(taken, person_tags=[("I", "data", (-0.5,), (1.0,), 1.0, "Andrew")])
    assert "I" not in again.made
    defined = eye.define("I", "the speaker, left unsaid", "Andrew")
    assert defined is pair and defined.kind == "concept"
    assert eye.concept_activation.own.count("I") == 1


def test_an_eye_saved_and_loaded_sees_exactly_as_before(taught, tmp_path):
    eye, rng = taught
    eye.need_action("say", ["bright", "dark"])
    piece = _picture(eye, rng, 205)
    eye.save(tmp_path / "eye.pt")
    back = Eye.load(tmp_path / "eye.pt", device="cpu")
    before, after = eye.see(piece), back.see(piece)
    assert before.cycles == after.cycles and before.tags == after.tags
    assert torch.allclose(before.master, after.master)
    assert [(s["action"], s["choice"]) for s in before.actions] == \
           [(s["action"], s["choice"]) for s in after.actions]
    assert back.concepts.pairs["bright"].definition == "a lot of light"
    assert back.history[:-len(after.actions) or None] == eye.history[:-len(before.actions) or None]


def test_a_saved_eye_of_the_wrong_form_is_refused(tmp_path):
    torch.save({"form": "something else"}, tmp_path / "x.pt")
    with pytest.raises(ValueError):
        Eye.load(tmp_path / "x.pt")


def test_the_eye_s_own_actions_come_back_as_previous_actions():
    eye = Eye(slots=4, device="cpu")
    assert eye.previous_actions() is None
    eye.history = [{"action": "say", "choice": "hello", "strength": 0.5, "piece": "piece 1"}]
    before = eye.previous_actions()
    assert before.modality == "previous actions"
    assert before.metadata.origin.maker == "the Eye itself"
    data, meta = eye.heads.readers["text"].read("and then")
    seen = eye.see(eye.heads.take("text", data, meta), previous=True)
    assert seen.looks == 4, "the text's two sides and the previous actions' two sides are all looked at"
    eye.forget_previous_actions()
    assert eye.previous_actions() is None


def test_the_prime_space_tracks_how_many_writers_share_each_slot():
    space = PrimeSpace(4)
    assert space.overlap() == [0.0] * 4
    space.settle([("a", identity("a"), 1.0)])
    alone = space.overlap()
    assert max(alone) <= 1.0 + 1e-6
    space.settle([("b", identity("b"), 1.0)])
    assert max(space.overlap()) > max(alone)


def test_attached_tags_refeed_through_the_same_population_and_record_stop_reason():
    """Intention: when a concept fires on a 1x1 look (no spatial children) and unfired concepts remain in the
    population, the enriched look is refed through the same population with its attached tags, and the run
    records why the concept and action loops settled.
    """
    eye = Eye(slots=4, device="cpu")
    eye.define("first_tag", "fires on raw data", "Andrew")
    eye.define("second_tag", "fires after first_tag is attached", "Andrew")
    pos = np.full((1, 1, 1), 220, dtype=np.uint8)
    neg = np.full((1, 1, 1), 20, dtype=np.uint8)
    for _ in range(25):
        eye.teach("first_tag", eye.heads.take("picture", pos, Metadata("picture")), True)
        eye.teach("first_tag", eye.heads.take("picture", neg, Metadata("picture")), False)
    seen = eye.see(eye.heads.take("picture", pos, Metadata("picture")), quiet=True)
    assert seen.refeeds >= 1, "a hit look with unfired concepts in the population is refed with its attached tags"
    assert seen.stop_reason in ("activation settled", "population settled")
    assert seen.action_stop_reason in ("activation settled", "actions settled")
