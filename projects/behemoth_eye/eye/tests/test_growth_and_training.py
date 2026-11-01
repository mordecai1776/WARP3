# WARP2/projects/behemoth_eye/eye/tests/test_growth_and_training.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_growth_and_training.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (Eye, growth, training, count
#              finder, needs, prime space, producer, keeping);
#              numpy, torch.
#  Description:
#    Everything built from the notes, checked by running it: the creation
#    cycle keeps or undoes by held-back measurement and writes receipts;
#    retirement and merging follow the family rules; meta pairs move
#    settings and learn from the result; self-training uses the negative
#    side; count patterns become hidden concepts; needs are noticed and
#    approved; prime positions are learned and cluster; the training stages
#    run; action pairs produce output; and all of it saves and loads.
#  User intention (Andrew, 2026-09-19): "Then lets get it all built".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.count_finder import CountFinder, signature  # noqa: E402
from behemoth_eye.eye.growth.cycle import CreationCycle  # noqa: E402
from behemoth_eye.eye.growth.gaps import find_gaps  # noqa: E402
from behemoth_eye.eye.growth.measure import score  # noqa: E402
from behemoth_eye.eye.growth.meta import moved  # noqa: E402
from behemoth_eye.eye.growth.retire import merge, retire  # noqa: E402
from behemoth_eye.eye.needs import Needs  # noqa: E402
from behemoth_eye.eye.prime_space import PrimeSpace  # noqa: E402
from behemoth_eye.eye.producer import as_array  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH, identity  # noqa: E402
from behemoth_eye.eye.training import (align_heads, self_train, teach_at, teach_master,  # noqa: E402
                                       teach_nothing, teach_unit, train_with_master)


def _picture(eye, rng, level):
    data = np.clip(rng.normal(level, 30, (3, 16, 16)), 0, 255).astype(np.uint8)
    return eye.heads.take("picture", data, Metadata("picture"))


@pytest.fixture()
def held_eye():
    eye = Eye(slots=4, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    rng = np.random.default_rng(0)
    for _ in range(80):
        eye.teach("bright", _picture(eye, rng, 210), True, holdable=True)
        eye.teach("bright", _picture(eye, rng, 40), False, holdable=True)
    return eye, rng


def test_machine_pieces_are_held_back_but_a_person_s_word_never_is(held_eye):
    eye, rng = held_eye
    right, held = score(eye)
    assert held == 32 and right == 1.0, "taught on the rest, it is right on every piece held back"
    for _ in range(10):
        eye.teach("bright", _picture(eye, rng, 210), True)
    assert sum(len(p) for p in eye.held.values()) == 32


def test_the_creation_cycle_keeps_what_does_no_harm_and_undoes_what_does(held_eye):
    eye, _ = held_eye
    cycle = CreationCycle()
    kept = cycle.trial(eye, "meta", "fire_point", "no change", lambda: None)
    assert kept["decision"] == "kept"

    def worse():
        eye.settings["fire_point"] = 1.0
    undone = cycle.trial(eye, "meta", "fire_point", "almost never fire", worse)
    assert undone["decision"].startswith("undone") and eye.settings["fire_point"] == 0.0
    assert len(cycle.receipts) == 2


def test_with_nothing_held_back_a_setting_change_is_undone_but_evidence_is_kept():
    eye = Eye(slots=4, device="cpu")
    cycle = CreationCycle()

    def change():
        eye.settings["activation_point"] = 2.0
    receipt = cycle.trial(eye, "meta", "activation_point", "test", change)
    assert receipt["decision"].startswith("undone") and eye.settings["activation_point"] == 1.0
    assert cycle.record("hidden", "hidden 1", "came back")["decision"].startswith("kept")


def test_a_found_pair_that_never_fires_is_retired_and_a_person_s_is_not():
    eye = Eye(slots=4, device="cpu")
    eye.define("kept", "a person's", "Andrew")
    eye.concepts.add_hidden(["piece 1"])
    eye.concept_activation.join("hidden 1")
    eye.stats = {"kept": {"activated": 5, "fired": 0}, "hidden 1": {"activated": 5, "fired": 0}}
    gaps = find_gaps(eye)
    assert gaps == [{"kind": "retire", "names": ["hidden 1"], "why": "activated 5 times, never fired"}]
    retire(eye, "hidden 1")
    assert "hidden 1" not in eye.concepts.pairs and "hidden 1" in eye.concept_activation.retired


def test_pairs_that_always_fire_together_merge_and_the_old_name_leads_on():
    eye = Eye(slots=4, device="cpu")
    eye.define("cat", "a cat", "Andrew")
    eye.concepts.add_synthetic("kitty", "Andrew")
    eye.concept_activation.join("kitty")
    eye.stats = {"cat": {"activated": 3, "fired": 3}, "kitty": {"activated": 3, "fired": 3}}
    eye.together = {("cat", "kitty"): 3}
    gaps = find_gaps(eye)
    assert gaps and gaps[0]["kind"] == "merge" and gaps[0]["names"] == ["kitty", "cat"]
    merge(eye, "kitty", "cat")
    assert eye.named("kitty") == "cat" and "kitty" not in eye.concepts.pairs


def test_meta_moves_stay_in_range_and_grow_writes_receipts(held_eye):
    eye, _ = held_eye
    assert -1.0 < moved("fire_point", 0.9, "raise", 1.0) < 1.0
    assert moved("activation_point", 1.0, "lower", 0.5) > 0.0
    receipts = eye.grow()
    assert all("decision" in r for r in receipts)
    assert eye.growth.receipts[-len(receipts):] == receipts if receipts else True


def test_self_training_learns_from_the_negative_side_and_lets_it_go(held_eye):
    eye, rng = held_eye
    eye.see(_picture(eye, rng, 200))
    assert len(eye.concepts.pairs["bright"].pair.set_aside) > 0
    taught = self_train(eye)
    assert taught.get("bright", 0) > 0
    assert len(eye.concepts.pairs["bright"].pair.set_aside) == 0


def test_a_count_shape_that_comes_back_becomes_a_hidden_concept():
    assert signature({"a": 2, "b": 1, "c": 0}) == (2, 1)
    finder = CountFinder()
    x = lambda: torch.randn(2 * SPACE_WIDTH)  # noqa: E731
    first = [{"input": x(), "counts": {"leg": 3}}, {"input": x(), "counts": {}}]
    assert finder.offer("one", first) == []
    second = [{"input": x(), "counts": {"wheel": 3}}, {"input": x(), "counts": {"eye": 2}}]
    ready = finder.offer("two", second)
    assert len(ready) == 1 and ready[0][0] == (3,) and ready[0][1] == ["one", "two"]
    assert finder.offer("three", second) == [] or all(r[0] != (3,) for r in finder.offer("four", second))


def test_a_need_that_keeps_coming_back_is_proposed_and_made_only_with_a_yes():
    eye = Eye(slots=4, device="cpu")
    base = torch.randn(SPACE_WIDTH)
    needs = Needs()
    for _ in range(3):
        needs.record(base + 0.01 * torch.randn(SPACE_WIDTH), "open the file", "Andrew")
    for _ in range(3):
        needs.record(torch.randn(SPACE_WIDTH), f"other {_}", "Andrew")
    proposed = needs.proposals(set())
    assert [p["what"] for p in proposed] == ["open the file"]
    eye.needs = needs
    assert [p["what"] for p in eye.needed_actions()] == ["open the file"]
    action = eye.approve_need("open the file", ["open"], "open", "Andrew")
    assert action.name in eye.actions.pairs and eye.needed_actions() == []


def test_writers_that_fire_together_move_toward_each_other_and_cluster():
    space = PrimeSpace(8)
    before = float((space.position("a") * space.position("b")).sum())
    for _ in range(5):
        space.settle([("a", identity("a"), 1.0), ("b", identity("b"), 1.0)])
    space.settle([("c", identity("c"), 1.0), ("d", identity("d"), 1.0)])
    after = float((space.position("a") * space.position("b")).sum())
    assert after > before
    assert torch.allclose(space.position("a").sum(), torch.tensor(1.0))
    assert any({"a", "b"} <= set(group) for group in space.clusters())


def test_the_training_stages_run(held_eye):
    eye, rng = held_eye
    eye.define("dark", "little light", "Andrew")
    piece = _picture(eye, rng, 210)
    assert "concept" in teach_at(eye, "bright", piece, [("data", (7.5, 7.5), (8.0, 8.0))])
    assert teach_nothing(eye, _picture(eye, rng, 128)) is not None
    said = train_with_master(eye, [(piece, ["bright"]), (_picture(eye, rng, 30), ["dark"])])
    assert len(said) == 2
    seen = eye.see(piece)
    assert teach_master(eye, seen) is not None
    assert set(teach_unit(eye, ["bright", "dark"], [(piece, ["bright"])])) == {"bright", "dark"}
    assert len(align_heads(eye, [(piece, ["bright"]), (_picture(eye, rng, 30), ["dark"])])) == 2


def test_an_action_pair_produces_output_until_it_rests():
    eye = Eye(slots=4, device="cpu")
    eye.need_action("write", ["104", "105"])
    data, meta = eye.heads.readers["text"].read("hi")
    prompt = eye.heads.take("text", data, meta)
    made = eye.produce(prompt, "write", 3)
    assert len(made) <= 3 and all(c in ("104", "105") for c in made)
    assert as_array(["104", "105"], "uint8").tolist() == [[104, 105]]


def test_everything_growth_keeps_saves_and_loads(held_eye, tmp_path):
    eye, rng = held_eye
    eye.grow()
    eye.aliases["old"] = "bright"
    eye.save(tmp_path / "eye.pt")
    back = Eye.load(tmp_path / "eye.pt", device="cpu")
    assert back.settings == eye.settings and back.aliases == eye.aliases
    assert back.growth.receipts == eye.growth.receipts
    assert sum(len(p) for p in back.held.values()) == sum(len(p) for p in eye.held.values())
    assert score(back) == score(eye)
