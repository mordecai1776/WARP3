# WARP3/projects/behemoth_eye/eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/chain_turns.py (ChainTurns, chain_below); eye/chain_places.py (box_of, chain_places);
#              eye/subnetwork_hold.py (SubnetworkHold);
#              eye/dependencies.py (Dependencies.under); eye/tree_shape.py (tree_shape); the Eye, its web head and
#              WarpEye (lessons on a real piece; trees.json at a save); warp2/make/training_needs.py (eye_trees,
#              STEPS_FOR); warp2/work/side/need.py (answered_needs).
#  Description:
#    A concept is taught with its chain held and with it free, in the same measure (BUILD_LOG 2927). Checked: the
#    turns go held, free, held, free and are never more than one apart; the chain is given lowest layer first; a
#    held lesson freezes the subnetwork and a free one does not, and a pair with no subnetwork counts no turn; on
#    a real piece the free lesson teaches the chain's token pairs first and the held one teaches none; the chain is
#    taught in the measure of the time the held lessons took, a few at a time; a hidden concept in the chain is
#    taught where what feeds it is together, after the layer it stands on (BUILD_LOG 2932); the turns
#    are kept with the Eye; and the shape of the trees is written at a save, read as a need, and answered by the
#    Eye's lesson steps.
#  User intention (Andrew, 2026-12-13 18:36): "when they are frozen is improtant and it should train with and
#    without in the same measure." - "do so".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.chain_places import box_of, chain_places  # noqa: E402
from behemoth_eye.eye.chain_turns import ChainTurns, chain_below  # noqa: E402
from behemoth_eye.eye.dependencies import Dependencies  # noqa: E402
from behemoth_eye.eye.subnetwork_hold import SubnetworkHold  # noqa: E402
from behemoth_eye.eye.tree_shape import tree_shape  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB, WarpEye  # noqa: E402


def test_the_turns_go_held_then_free_and_stay_even():
    """Intention: held first, then free, about and about - never more than one apart; kept and restored the same."""
    turns, said = ChainTurns(), []
    for _ in range(6):
        free = turns.free_next("cat")
        turns.took("cat", free)
        said.append(free)
        held_n, free_n = turns.turns["cat"]
        assert 0 <= held_n - free_n <= 1
    assert said == [False, True, False, True, False, True] and turns.turns["cat"] == [3, 3]
    assert ChainTurns.restore(turns.kept()).turns == turns.turns and ChainTurns.restore(None).turns == {}


def test_the_chain_is_given_lowest_layer_first():
    """Intention: whole stands on part and t3; part stands on t1 and t2 - the tokens come before part, each once,
    never whole itself; a loop is not followed twice."""
    under = {"whole": ["part", "t3"], "part": ["t1", "t2"], "t1": ["whole"]}
    chain = chain_below("whole", lambda name: under.get(name, []))
    assert sorted(chain) == ["part", "t1", "t2", "t3"]
    assert chain.index("t1") < chain.index("part") and chain.index("t2") < chain.index("part")


def test_what_feeds_a_pair_is_read_from_its_own_side():
    """Intention: the pairs it fired on at least as much as usual - the same rule as what a pair feeds."""
    deps = Dependencies()
    deps.saw("x", {"often": 9.0, "once": 1.0})
    assert deps.under("x") == ["often"] and deps.under("often") == []


def _eye_with_tree() -> tuple:
    """Intention: an Eye where "pet" stands on the tokens "fur" and "paw", each awake, and a piece with both."""
    eye = Eye(slots=2, device="cpu")
    data, meta = eye.heads.readers[WEB].read({"fur": 1.0, "paw": 1.0, "sky": 1.0})
    taken = eye.heads.take(WEB, data, meta)
    eye.see(taken)
    eye.define("pet", "a pet", "test")
    # Intention: strong links, so what a lesson adds from the piece does not change who counts as feeding pet.
    eye.concept_dependencies.saw("pet", {"fur": 100.0, "paw": 100.0})  # fault: ok a stand-in weight, far above a lesson's
    for name in ("fur", "paw", "pet"):
        assert eye.concepts.pairs[name].pair is not None
    return eye, taken


def test_a_held_lesson_freezes_the_subnetwork_and_a_free_one_does_not():
    """Intention: pet's first lesson holds fur and paw still; its second leaves them free; a pair with nothing
    under it, and a token's own pair, count no turn."""
    eye, _ = _eye_with_tree()
    fur = eye.concepts.pairs["fur"].pair
    with SubnetworkHold(eye, "pet") as first:
        assert not first.free and fur.frozen
    assert not fur.frozen
    with SubnetworkHold(eye, "pet") as second:
        assert second.free and not fur.frozen
    assert eye.chain_turns.turns["pet"] == [1, 1]
    eye.concept_dependencies.saw("fur", {"paw": 1.0})
    with SubnetworkHold(eye, "fur"):
        assert eye.concepts.pairs["paw"].pair.frozen, "a token's pair holds what is under it, as before"
    assert "fur" not in eye.chain_turns.turns, "a token's own pair takes no turn"
    eye.define("alone", "nothing under it", "test")
    with SubnetworkHold(eye, "alone"):
        pass
    assert "alone" not in eye.chain_turns.turns
    with SubnetworkHold(eye, "pet", count=False) as inside:
        assert not inside.free and fur.frozen
    assert eye.chain_turns.turns["pet"] == [1, 1]


def test_on_a_real_piece_the_free_lesson_teaches_the_chain_first_and_the_held_one_does_not(monkeypatch):
    """Intention: pet is taught the same piece twice - the held lesson teaches no chain member; the free one teaches
    fur and paw their own places before pet's own pair learns, and never sky (not under pet)."""
    eye, taken = _eye_with_tree()
    from behemoth_eye.eye.heads import placed
    from behemoth_eye.eye.eye import sides_of
    sides = sides_of(taken)
    tags, _ = eye.token_layer(taken, sides)
    name, center, span, _ = next(p for p in placed(taken) if p[0] == "fur")
    here, away = eye.here_and_away(sides, "data", center, span)
    order = []
    for one in ("fur", "paw", "sky", "pet"):
        pair = eye.concepts.pairs[one].pair
        monkeypatch.setattr(pair, "learn", lambda *a, _n=one, _real=pair.learn, **k: (order.append(_n), _real(*a, **k))[1])
    held = eye.teach_looks("pet", sides, here, away, tags)
    assert held["chain"]["free"] is False and held["chain"]["taught"] == [] and set(order) == {"pet"}
    del order[:]
    free = eye.teach_looks("pet", sides, here, away, tags)
    assert free["chain"]["free"] and free["chain"]["taught"] and set(free["chain"]["taught"]) <= {"fur", "paw"}
    first_pet = order.index("pet")
    assert set(order[:first_pet]) == set(free["chain"]["taught"]) and set(order[first_pet:]) == {"pet"}
    assert eye.chain_turns.turns["pet"] == [1, 1] and "fur" not in eye.chain_turns.turns
    # Intention: the same measure in time - the chain is taught no longer than the held lessons took (but for the
    # one member a free lesson always teaches), and the next free lesson carries on, so both are reached.
    eye.teach_looks("pet", sides, here, away, tags)
    again = eye.teach_looks("pet", sides, here, away, tags)
    assert again["chain"]["free"] and set(free["chain"]["taught"]) | set(again["chain"]["taught"]) == {"fur", "paw"}
    assert "sky" not in order


def test_a_hidden_concept_has_its_place_where_what_feeds_it_is_together():
    """Intention (BUILD_LOG 2932): the smallest place holding two or more of its feeders on one side; none with
    fewer than two; a hidden concept on top of a hidden concept finds the lower one's place worked out first."""
    fur, paw, far = ("data", (2.0, 2.0), (2.0, 2.0)), ("data", (6.0, 4.0), (2.0, 4.0)), ("other", (1.0,), (1.0,))
    assert box_of([fur, paw]) == ("data", (4.0, 3.5), (6.0, 5.0))
    assert box_of([fur]) is None and box_of([]) is None and box_of([fur, far]) is None
    assert box_of([fur, far, paw]) == box_of([fur, paw])
    kinds = {"fur": "synthetic", "paw": "synthetic", "tail": "synthetic", "h1": "hidden", "h2": "hidden",
             "h3": "hidden", "pet": "concept"}
    under = {"h1": ["fur", "paw"], "h2": ["h1", "tail"], "h3": ["fur", "sky"], "pet": ["h2"]}
    tail = ("data", (9.0, 9.0), (2.0, 2.0))
    places = chain_places(["fur", "paw", "h1", "tail", "h2", "h3", "pet"], {"fur": fur, "paw": paw, "tail": tail},
                          kinds.get, lambda name: under.get(name, []))
    assert places["h1"] == box_of([fur, paw]) and places["h2"] == box_of([places["h1"], tail])
    assert "h3" not in places, "one feeder on the piece is not together with anything"
    assert "pet" not in places, "a named concept has no place of its own here - it is the one being taught"


def test_a_free_lesson_teaches_a_hidden_concept_between_the_tokens_and_the_concept():
    """Intention (BUILD_LOG 2932): a hidden concept fed by fur and paw, and feeding pet, is taught on pet's free
    lessons - after fur and paw, the layer it stands on - and learns there what it rests on."""
    eye, taken = _eye_with_tree()
    from behemoth_eye.eye.heads import placed
    from behemoth_eye.eye.eye import sides_of
    hidden = eye.concepts.add_hidden(["a piece"], ()).name
    eye.concept_activation.join(hidden)
    eye.concept_dependencies.saw(hidden, {"fur": 100.0, "paw": 100.0})  # fault: ok stand-in weights, as above
    eye.concept_dependencies.saw("pet", {hidden: 1000.0})  # fault: ok far above the tokens' own, so it is what feeds pet
    assert chain_below("pet", eye._under)[-1] == hidden
    sides = sides_of(taken)
    tags, _ = eye.token_layer(taken, sides)
    name, center, span, _ = next(p for p in placed(taken) if p[0] == "fur")
    here, away = eye.here_and_away(sides, "data", center, span)
    taught = []
    for _ in range(12):  # fault: ok enough lessons for the time-measured chain to reach its last member
        taught += eye.teach_looks("pet", sides, here, away, tags)["chain"]["taught"]
        if hidden in taught:
            break
    assert hidden in taught and "sky" not in taught
    assert {"fur", "paw"} & set(taught[:taught.index(hidden)]), "the layer it stands on was taught before it"
    assert eye.concepts.pairs[hidden].pair is not None, "it learned"
    assert set(eye.concept_dependencies.under(hidden)) == {"fur", "paw"}


def test_a_wide_chain_is_taught_a_few_at_a_time_in_the_measure_of_the_held_lessons():
    """Intention: the room for the chain is what the held lessons took less what the chain has had; where a free
    lesson stopped is kept for the next."""
    turns = ChainTurns()
    assert turns.chain_room("big") == 0.0 and turns.reached("big") == 0
    turns.took("big", False)
    turns.held_took("big", 2.0)
    assert turns.chain_room("big") == 2.0
    turns.took("big", True)
    turns.chain_took("big", 1.5, 3)
    assert turns.chain_room("big") == 0.5 and turns.reached("big") == 3
    back = ChainTurns.restore(turns.kept())
    assert back.turns == turns.turns and back.spent == turns.spent


def test_the_shape_of_the_trees_is_counted():
    """Intention: of pet, fur, paw and sky - fur and paw feed pet; pet and sky feed nothing bigger: thin is two of
    four. A link into a token's own pair (paw into sky) is not a funnel and is not counted (BUILD_LOG 2929)."""
    pair = lambda kind: SimpleNamespace(kind=kind)  # noqa: E731
    deps = Dependencies()
    deps.saw("pet", {"fur": 1.0, "paw": 1.0})
    deps.saw("sky", {"paw": 1.0, "fur": 1.0})
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"fur": pair("synthetic"), "paw": pair("synthetic"),
                                                          "sky": pair("synthetic"), "pet": pair("concept")}),
                          concept_dependencies=deps, prerequisites=None)
    shape = tree_shape(eye)
    assert shape == {"concepts": 4, "feed_something": 2, "above_tokens": 1, "above_tokens_fed": 1, "thin": 0.5}


def test_the_turns_and_the_tree_reading_are_kept_at_a_save_and_read_as_a_need(tmp_path):
    """Intention: saved and opened again, the turns are as they were; trees.json is beside the Eye; the warp reads
    it as the need "the Eye's trees", answered by the Eye's lesson steps."""
    from warp2.make.training_needs import STEPS_FOR, eye_trees
    from warp2.work.side.need import answered_needs
    state = tmp_path / "state"
    warp = WarpEye(state / "models" / "eye")
    eye = warp.eye
    data, meta = eye.heads.readers[WEB].read({"fur": 1.0, "paw": 1.0})
    eye.see(eye.heads.take(WEB, data, meta))
    eye.define("pet", "a pet", "test")
    eye.concept_dependencies.saw("pet", {"fur": 1.0})
    eye.chain_turns.took("pet", False)
    warp.save(force=True)
    back = WarpEye(state / "models" / "eye")
    assert back.eye.chain_turns.turns == {"pet": [1, 0]}
    from warp2.record.kept_file import read_kept
    shape = read_kept(state / "models" / "eye" / "trees.json", None)
    assert shape["concepts"] == len(eye.concepts.pairs) and 0.0 < shape["thin"] < 1.0
    row = eye_trees(state)
    assert row["kind"] == "eye_trees" and row["need"] == round(shape["thin"], 4)
    assert eye_trees(tmp_path / "nowhere") is None
    answered = answered_needs([row])
    assert set(answered) == set(STEPS_FOR["eye_trees"]) and answered["train_eye"] == row["need"]
