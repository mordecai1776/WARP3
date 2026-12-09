# WARP3/projects/behemoth_eye/eye/tests/test_web_and_stages.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_web_and_stages.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (heads/tag_tokens, Eye, continual,
#              graduation, synthetic/converging, hidden_finder, tags,
#              tensegrity, keeping, warp_eye); numpy, torch.
#  Description:
#    The fixes of #110-#112, checked by running them: tags, text and code
#    are one web of tag-tokens seen as a link grid, back exactly; tag-tokens nobody owns are held
#    by synthetic pairs, given-together tokens held together; a token that
#    agrees with a concept converges into it; graduation by majority
#    agreement; hidden concepts from overlapping firing; continual input in
#    stages grouped by thing; tensegrity groups of groups until it stops;
#    all of it saved and loaded; the WARP's parts read named numbers as
#    tag-tokens.
#  User intention (Andrew, 2026-09-19): "tags are tokens"; "ok now need to
#    build all of this in and leave detailed notes of what you leave out".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.continual import Continual  # noqa: E402
from behemoth_eye.eye.graduation import Graduation  # noqa: E402
from behemoth_eye.eye.heads import WEB, placed  # noqa: E402
from behemoth_eye.eye.hidden_finder import HiddenFinder  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH  # noqa: E402
from behemoth_eye.eye.synthetic.converging import Convergence, agreement  # noqa: E402
from behemoth_eye.eye.tags import Tag  # noqa: E402
from behemoth_eye.eye.tensegrity import PairTrainable, Tensegrity  # noqa: E402
from behemoth_eye.eye.tensegrity.groups import unit_pull  # noqa: E402
from behemoth_eye.eye.warp_eye import EyeBook, WarpEye  # noqa: E402
from behemoth_eye.pairs import targets  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402

NESTED = [{"name": "bear", "says": "a big animal", "why": "seen", "weight": 0.5,
           "holds": [{"name": "fur", "says": "", "why": "", "weight": 1.0, "holds": []}]},
          {"name": "cave", "weight": 2.0, "holds": [], "confidence": 0.9, "history": ["made"]}]


def _piece(eye, tags):
    data, meta = eye.heads.readers[WEB].read(tags)
    return eye.heads.take(WEB, data, meta)


def test_tags_text_and_code_are_one_web_seen_as_a_link_grid_and_come_back_exactly():
    eye = Eye(slots=2, device="cpu")
    reader = eye.heads.readers[WEB]
    data, meta = reader.read(NESTED)
    names = [n["name"] for n in meta.extra["nodes"]]
    assert names == ["bear", "a", "big", "animal", "seen", "fur", "cave"]
    kinds = meta.extra["kinds"]
    assert data.shape == (1 + len(kinds), 7, 7) and kinds == ["holds", "next", "says", "why"]
    assert [float(data[0, i, i]) for i in range(7)] == [0.5, 1.0, 1.0, 1.0, 1.0, 1.0, 2.0]
    grid = {k: data[1 + c] for c, k in enumerate(kinds)}
    assert grid["holds"][0, 5] == 1.0 and grid["says"][0, 1] == 1.0 and grid["why"][0, 4] == 1.0
    assert grid["next"][1, 2] == 1.0 and grid["next"][0, 6] == 1.0
    assert reader.write(data, meta) == [{**NESTED[0], "holds": [dict(NESTED[0]["holds"][0])]}, dict(NESTED[1])]
    taken = eye.heads.take(WEB, data, meta)
    assert placed(taken)[0] == ("bear", (2.5, 2.5), (6.0, 6.0), 0.5)
    code = "def f(x):\n    y = x + 1\n    return y\nprint(f(2))"
    cdata, cmeta = reader.read(code)
    assert reader.write(cdata, cmeta) == code
    nodes = cmeta.extra["nodes"]
    assert nodes[0]["name"] == "def" and nodes[0]["end"] == 12 and nodes[6]["depth"] == 1
    linked, lmeta = reader.read([{"name": "a", "weight": 1.0, "holds": [], "links": ["b"]},
                                 {"name": "b", "weight": 1.0, "holds": []}])
    assert linked[1 + lmeta.extra["kinds"].index("link"), 0, 1] == 1.0
    flat, flat_meta = reader.read({"x": 1.0, "y": -2})
    assert flat.shape == (1, 2, 2) and reader.write(flat, flat_meta) == {"x": 1.0, "y": -2.0}
    empty, empty_meta = reader.read({})
    assert empty.shape == (1, 1, 1) and placed(eye.heads.take(WEB, empty, empty_meta)) == []


def test_each_token_nobody_owns_gets_its_own_synthetic_pair_trained_from_it():
    """Intention (Andrew, 2026-11-10 18:10: "Anything that is given a token gets a synthetic pair"; BUILD_LOG 1508):
    one token, one synthetic pair of its own name - not a numbered pair holding the piece's new tokens together."""
    eye = Eye(slots=2, device="cpu")
    eye.define("bear", "a big animal", "Andrew")
    seen = eye.see(_piece(eye, NESTED))
    tokens = [t["name"] for t in seen.tags if t["by"] == "token"]
    assert tokens == ["bear", "a", "big", "animal", "seen", "fur", "cave"]
    synthetic = {p.name: p for p in eye.concepts.pairs.values() if p.kind == "synthetic"}
    assert set(synthetic) == {"a", "big", "animal", "seen", "fur", "cave"}
    assert all(set(pair.holds) == {name} for name, pair in synthetic.items())
    assert set(seen.made) >= set(synthetic) and eye.untrained == set(synthetic)
    fur = eye.token_pieces["fur"]
    assert eye.heads.readers[WEB].write(fur.data, fur.metadata) == [("bear", 0.5), ("fur", 1.0)]
    done = eye.train_held(made=1, limit=1)
    assert done and eye.untrained == set()
    assert eye.knowledge["fur"]["maps"]
    eye.see(_piece(eye, {"fur": 1.0, "den": 0.5, "bear": 1.0}))
    assert eye.concepts.pairs["den"].kind == "synthetic" and set(eye.concepts.pairs["den"].holds) == {"den"}
    eye.define("den", "where a bear sleeps", "Andrew")
    assert eye.concepts.pairs["den"].kind == "concept"
    rows = eye.piece_rows(_piece(eye, {"fur": 1.0}))
    other = eye.piece_rows(_piece(eye, {"cave": 1.0}))
    assert not torch.equal(rows, other)


def _tag(name, center, strength, by):
    return Tag(name, "data", (float(center),), (1.0,), float(strength), by, False, 0, "x")


def test_a_token_that_agrees_with_a_concept_converges_into_it():
    same = [_tag("fur", 3, 1.0, "token")]
    assert abs(agreement(same, [_tag("bear", 3, 0.8, "pair:bear")]) - 1.0) < 1e-9
    assert agreement(same, [_tag("bear", 30, 0.8, "pair:bear")]) < 1e-6
    watch = Convergence()
    for place in (3, 9):
        watch.offer([_tag("fur", place, 1.0, "token"), _tag("bear", place, 0.8, "pair:bear"),
                     _tag("cave", place + 40, 1.0, "token"), _tag("sky", place + 80, 0.7, "pair:sky")],
                    {"fur", "cave"}, {"bear", "sky"})
    ready = watch.ready({"fur", "cave"}, {"bear", "sky"})
    assert [(t, c) for t, c, _ in ready] == [("fur", "bear")]
    kept = Convergence()
    kept.restore(watch.kept())
    assert kept.ready({"fur", "cave"}, {"bear", "sky"}) == ready
    watch.forget("fur")
    assert watch.ready({"fur", "cave"}, {"bear", "sky"}) == []


def test_graduation_needs_a_majority_of_at_least_two_sources():
    votes = Graduation()
    assert votes.vote("hidden 1", "Bear", "model A", "a big animal") is None
    assert votes.vote("hidden 1", "wolf", "model B") is None
    assert votes.vote("hidden 1", "bear ", "the web") == ("Bear", "a big animal", ["model A", "the web"])
    assert votes.vote("hidden 2", "bear", "model A") is None
    assert votes.vote("hidden 2", "wolf", "model B") is None
    eye = Eye(slots=2, device="cpu")
    eye.see(_piece(eye, {"fur": 1.0, "claw": 1.0}))
    holder = next(n for n, p in eye.concepts.pairs.items() if p.kind == "synthetic")
    assert eye.propose_name(holder, "bear parts", "model A") is None
    receipt = eye.propose_name(holder, "bear parts", "the web", "what a bear has")
    assert receipt["role"] == "graduate"
    made = eye.concepts.pairs["bear parts"]
    assert made.kind == "concept" and made.definition == "what a bear has" and not made.holds
    assert eye.named("fur") == "bear parts" and holder not in eye.concepts.pairs


def test_hidden_concepts_come_from_overlapping_firing_that_comes_back():
    finder = HiddenFinder(key_width=2)
    a, b = torch.tensor([1.0, 0.0, 5.0]), torch.tensor([0.0, 1.0, -5.0])
    assert finder.offer("p1", torch.stack([a, b]), ["A", "B"]) == []
    ready = finder.offer("p2", torch.stack([a + 0.01, b - 0.01]), ["A2", "B2"])
    assert len(ready) == 2 and sorted(ready[0].notes) == ["p1", "p2"]
    eye = Eye(slots=2, device="cpu")
    width = SPACE_WIDTH * 2
    bear, sky = torch.randn(width), torch.randn(width)
    made = []
    for n in range(2):
        run = SimpleNamespace(first_state=None, signatures=[
            (bear + 0.001 * n, {"cat": 0.4, "dog": 0.3}), (sky, {"cat": -0.5, "dog": -0.4})])
        made += eye._overlapping_from(f"piece {n}", run)
    assert len(made) == 2
    found = eye.concepts.pairs[made[0]]
    assert found.kind == "hidden" and set(found.signature) == {"cat", "dog"}
    assert "overlapping firing" in eye.growth.receipts[-1]["why"]


def test_continual_input_goes_in_stages_grouped_by_thing():
    flow = Continual()
    g = torch.Generator().manual_seed(0)
    a, b = torch.zeros(8), torch.zeros(8)
    a[0], b[1] = 1.0, 1.0
    said = []
    for _ in range(5):
        reading = a + 0.05 * torch.randn(8, generator=g)
        stage, how = flow.place(reading)
        stage.take("p", reading)
        said.append((stage, how))
    assert {s.number for s, _ in said} == {0}
    to_b, how = flow.place(b)
    to_b.take("p", b)
    assert how == "new stage" and to_b.thing == 1
    back, how = flow.place(a)
    assert how == "back to thing 0" and back.thing == 0 and back.number == 2
    assert [s.number for s in flow.of_thing(0)] == [0, 2]
    eye = Eye(slots=2, device="cpu")
    seen = eye.stream([_piece(eye, {"x": 1.0}), _piece(eye, {"x": 1.0})])
    assert [(s.stage, s.thing) for s in seen] == [(0, 0), (0, 0)]
    assert eye.continual.stages[0].pieces == [s.piece for s in seen]
    eye.new_source()
    assert eye.continual.stages == []


def test_tensegrity_groups_groups_until_it_stops():
    rows = torch.arange(16.0).reshape(4, 4)
    pull = unit_pull(rows, [[0, 1], [2, 3], [0], [3]])
    assert pull.shape == (4, 4) and float(pull[1][0]) == 4.5
    pair = PopPair("levels test", ["a", "b"], VECTOR, "cpu", width=16)
    g = torch.Generator().manual_seed(0)
    x = torch.randn(8, 16, generator=g)
    y = torch.tensor([0 if float(r[0]) > 0 else 1 for r in x])
    knowledge = Tensegrity(most=3).run(PairTrainable(pair, x, targets.normal(y, 2)))
    levels = {g["level"] for g in knowledge["groups"]}
    assert levels == {1, 2}


def test_everything_new_is_saved_and_loaded(tmp_path):
    eye = Eye(slots=2, device="cpu")
    eye.see(_piece(eye, NESTED))
    eye.graduation.vote("hidden 9", "x", "a")
    eye.convergence.pairs[("fur", "bear")] = (1.5, 2)
    eye.hold("bear", eye.heads.take(WEB, *eye.heads.readers[WEB].read({"a": 1.0})), True)
    eye.save(tmp_path / "eye.pt")
    back = Eye.load(tmp_path / "eye.pt")
    # Intention (Andrew 2026-11-10 18:10, BUILD_LOG 1508): each token its own synthetic pair - every one of them, and
    # what each holds, comes back as it was saved (no numbered holder any more).
    synthetic = {name: pair.holds for name, pair in eye.concepts.pairs.items() if pair.kind == "synthetic"}
    assert synthetic and {name: pair.holds for name, pair in back.concepts.pairs.items()
                          if pair.kind == "synthetic"} == synthetic
    assert back.concepts.synthetic_made == eye.concepts.synthetic_made
    assert back.graduation.votes == eye.graduation.votes
    assert back.convergence.pairs == eye.convergence.pairs
    held = back.held["bear"][0][0]
    assert placed(held) == [("a", (0.0, 0.0), (1.0, 1.0), 1.0)]
    assert set(back.token_pieces) == set(eye.token_pieces) and back.untrained == eye.untrained


def test_the_warps_parts_read_named_numbers_as_tag_tokens(tmp_path):
    book = EyeBook(tmp_path)
    part = book.pair("decide: go", ["yes", "no"], VECTOR)
    records = [{"kind:build": 1.0, "project:eye": 1.0}, {"kind:ask": 1.0, "project:warp": 1.0}]
    part.learn(records, ["yes", "no"])
    kept = book.warp.pending["decide: go"]
    assert kept[0][1] == WEB and kept[0][0] == records[0]
    said = part.read(records)
    assert len(said) == 2 and abs(sum(said[0].values()) - 1.0) < 1e-6
    book.save()
    WarpEye.forget(tmp_path)
    again = EyeBook(tmp_path)
    assert all(item[4] is not None for item in again.warp.pending["decide: go"])
    again.pair("decide: go", ["yes", "no"], VECTOR).learn([{"kind:build": 1.0}], ["yes"])
    assert len(again.warp.pending["decide: go"]) == 3
    WarpEye.forget(tmp_path)


def test_only_the_most_dominant_links_are_kept_and_each_joining_sees_both_tokens():
    from behemoth_eye.eye.heads import dominant, lines
    assert dominant({1: 5.0, 2: 0.1, 3: 0.1}) == {1: 5.0}
    assert dominant({1: 1.0, 2: 1.0, 3: 1.0}) == {1: 1.0, 2: 1.0, 3: 1.0}
    assert dominant({}) == {}
    eye = Eye(slots=2, device="cpu")
    reader = eye.heads.readers[WEB]
    data, meta = reader.read([{"name": "a", "weight": 1.0, "holds": [], "links": ["b", "c", "d"]},
                              {"name": "b", "weight": 5.0, "holds": []},
                              {"name": "c", "weight": 0.1, "holds": []},
                              {"name": "d", "weight": 0.1, "holds": []}])
    link = data[1 + meta.extra["kinds"].index("link")]
    assert list(link[0]) == [0.0, 5.0, 0.0, 0.0]
    assert reader.write(data, meta)[0]["links"] == ["b", "c", "d"]
    taken = eye.heads.take(WEB, data, meta)
    rows_and_columns = lines(taken)
    assert rows_and_columns[0] == ("a", (0.0, 1.5), (1.0, 4.0), 1.0)
    assert rows_and_columns[1] == ("a", (1.5, 0.0), (4.0, 1.0), 1.0)
    tags, tokens = eye.token_layer(taken)
    assert len(tokens) == 4 and len(tags.tags) == 12


def test_needs_are_kept_as_exact_sums_that_do_not_grow_with_use():
    from behemoth_eye.eye.needs import Needs, _mean_likeness
    needs = Needs()
    g = torch.Generator().manual_seed(1)
    rows = [torch.randn(8, generator=g) for _ in range(5)]
    for r in rows:
        needs.record(r, "same", "the WARP")
    units = torch.stack([r / r.norm() for r in rows])
    sims = units @ units.T
    exact = float(sims[~torch.eye(5, dtype=torch.bool)].mean())
    assert abs(_mean_likeness(needs.by_what["same"]["sum"], 5) - exact) < 1e-5
    back = Needs()
    back.restore(needs.kept())
    assert back.count == 5 and torch.allclose(back.total, needs.total)
    old = Needs()
    old.restore([{"master": r, "what": "same", "by": "x"} for r in rows])
    assert old.by_what["same"]["count"] == 5 and len(old.answers_for("same")) == 1


def test_the_map_says_which_examples_are_still_worth_training_on():
    knowledge = {"final": [0.1, 0.1, 0.9, 0.9, 0.1, 0.1],
                 "map": {"examples": [{"example": 0, "on_others": -0.5, "own": -0.1},
                                      {"example": 1, "on_others": -0.5, "own": -0.1},
                                      {"example": 2, "on_others": 0.0, "own": -0.1},
                                      {"example": 3, "on_others": 0.0, "own": -0.1},
                                      {"example": 4, "on_others": 0.2, "own": -0.1},
                                      {"example": 5, "on_others": 0.2, "own": -0.1}]}}
    keep = Eye._worth_keeping(3, [0, 0, 1, 1, 2, 2], knowledge)
    assert keep == [True, True, False]
    for e in knowledge["map"]["examples"][2:4]:
        e["own"] = 0.0
    assert Eye._worth_keeping(3, [0, 0, 1, 1, 2, 2], knowledge) == [True, False, False], \
        "a wrong piece its own training does not move is let go"


def test_the_eye_learns_to_say_answers_whole():
    from behemoth_eye.eye.turn_clock import turn
    from behemoth_eye.eye.warp_eye import WarpEye
    warp = WarpEye(None)
    hi = warp.piece([{"name": "user", "weight": 1.0, "says": "hi there", "holds": []}], WEB)
    time = warp.piece([{"name": "user", "weight": 1.0, "says": "what time is it", "holds": []}], WEB)
    assert warp.say(hi) == "" and not warp.can_say()
    # Intention: done when the Eye SAYS both, not when its set of answers to
    # learn is empty — an answer leaves that set once it is right, and the
    # other answer's lesson after it can make it forget (measured 2026-10-17:
    # with half-precision steps, as on the graphics card, the set emptied
    # while it said "hello friend!").
    for tries in range(60):
        with turn(5.0):
            warp.learn_to_say(hi, ["hello", ",", "friend", "!"])
            warp.learn_to_say(time, ["it", "is", "noon", "."])
        if warp.say(hi) == "hello, friend!" and warp.say(time) == "it is noon.":
            break
    where = warp.speaker.normal.device
    assert warp.say(hi) == "hello, friend!" and warp.say(time) == "it is noon.", \
        f"after {tries + 1} tries on {where}: {warp.say(hi)!r} / {warp.say(time)!r}, {len(warp.to_say)} still to learn"
    assert warp.speaking["longest"] == 4


def test_what_the_eye_cannot_say_yet_is_saved_and_each_place_of_a_reply_reads_its_own(tmp_path):
    from behemoth_eye.eye.warp_eye import WarpEye
    warp = WarpEye.for_state(tmp_path)
    hi = warp.piece([{"name": "user", "weight": 1.0, "says": "hi there", "holds": []}], WEB)
    warp.learn_to_say(hi, ["hello", ",", "friend", "!"], ["greeting"])
    assert warp.to_say and warp.speaking["concepts"] == ["greeting"]
    # Intention (BUILD_LOG 1495): a reply is read by place from one look; no two places read the same.
    rows = warp._say_rows_at(warp._look_to_say(hi), warp._prompt_part(hi), 3)
    assert not torch.equal(rows[0], rows[1]) and not torch.equal(rows[1], rows[2])
    warp.save()
    WarpEye.forget(tmp_path)
    again = WarpEye.for_state(tmp_path)
    assert again.to_say == warp.to_say and not again.can_say()
    WarpEye.forget(tmp_path)
