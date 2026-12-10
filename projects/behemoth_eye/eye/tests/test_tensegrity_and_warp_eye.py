# WARP3/projects/behemoth_eye/eye/tests/test_tensegrity_and_warp_eye.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_tensegrity_and_warp_eye.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (tensegrity, synthetic, Eye.learn_raw,
#              painter, warp_eye, warp_pictures), projects/behemoth_eye/pairs;
#              numpy, torch, PIL.
#  Description:
#    Tensegrity training and the WARP's one Eye, checked by running them:
#    the 1-2-3-5 pattern; a round measures what pulls what, tries every plan
#    from the checkpoint and keeps the best or stays; a weight stands for
#    trains; synthetic data keeps shape and type; one raw example plus made
#    data teaches a concept that tells new examples from void, even when
#    its networks were pruned to no node (2026-10-04); the painter
#    draws coarse to fine; every WARP part is a part of one Eye, taught,
#    read, trained by tensegrity from its kept examples, and saved whole;
#    pictures go through the Eye.
#  User intention (Andrew, 2026-09-19): claude/tensegrity_training.md.
# ============================================================================
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata, Origin  # noqa: E402
from behemoth_eye.eye.painter import Painter, looks_by_level  # noqa: E402
from behemoth_eye.eye.synthetic import synthetic_set  # noqa: E402
from behemoth_eye.eye.tensegrity import InfluenceMap, PairTrainable, Tensegrity  # noqa: E402
from behemoth_eye.eye.tensegrity.influence import measure  # noqa: E402
from behemoth_eye.eye.tensegrity.objective import undecided  # noqa: E402
from behemoth_eye.eye.tensegrity.counts import pattern  # noqa: E402
from behemoth_eye.eye.tensegrity.level import candidates, response  # noqa: E402
from behemoth_eye.eye.warp_eye import EyeBook, WarpEye  # noqa: E402
from behemoth_eye.eye.warp_pictures import EyePictures  # noqa: E402
from behemoth_eye.pairs import targets  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402


def test_the_counts_follow_one_two_three_five():
    assert list(itertools.islice(pattern(), 10)) == [1, 2, 3, 5, 10, 20, 30, 50, 100, 200]


def test_partials_are_only_read_where_the_field_is_known():
    field = {1: torch.tensor([-1.0]), 3: torch.tensor([-2.0])}
    assert candidates(field) == [0.0, 0.5, 1.0, 2.0, 3.0]
    assert float(response(field, 2.0)[0]) == -1.5
    assert float(response(field, 0.0)[0]) == 0.0


def _small_set():
    pair = PopPair("tensegrity test", ["a", "b"], VECTOR, "cpu", width=16)
    g = torch.Generator().manual_seed(0)
    x = torch.randn(8, 16, generator=g)
    y = torch.tensor([0 if float(r[0]) > 0 else 1 for r in x])
    return pair, PairTrainable(pair, x, targets.normal(y, 2))


def test_a_round_measures_what_pulls_what_and_keeps_the_best_or_stays():
    pair, trainable = _small_set()
    knowledge = Tensegrity().run(trainable)
    assert len(knowledge["pull"]) == 8 and len(knowledge["pull"][0]) == 8
    assert "plain" in {p["by"] for p in knowledge["plans"]}
    best = min(knowledge["plans"], key=lambda p: p["score"])
    if knowledge["chosen"].startswith("none"):
        assert best["score"][0] >= knowledge["goal_before"]
        assert knowledge["goal_after"] == knowledge["goal_before"]
    else:
        assert knowledge["chosen"] == best["by"]
        assert abs(knowledge["goal_after"] - best["score"][0]) < 1e-9
        assert knowledge["goal_after"] <= knowledge["goal_before"]
    mapped = knowledge["map"]
    assert sorted(e["example"] for e in mapped["examples"]) == list(range(8))
    one = mapped["examples"][0]
    assert set(one) >= {"own", "on_kinds", "helps", "hurts", "growth", "best_trains"}
    assert abs(one["growth"][min(one["growth"])] - 1.0) < 1e-6
    assert all("map_missed" in t and "together_differs" in t for t in mapped["trials"])


def test_a_later_timeout_keeps_the_completed_round(monkeypatch):
    from behemoth_eye.eye.tensegrity.trainable import TrainingBudgetExpired

    eye = Eye(slots=4, device="cpu")
    eye.define("left", "left side", "test")
    pieces = [(eye.heads.take("picture", picture, Metadata("picture")), label)
              for picture, label in [(np.zeros((3, 8, 8), dtype=np.uint8), True),
                                     (np.full((3, 8, 8), 128, dtype=np.uint8), False)]]
    calls = []

    def round_or_timeout(trainer, trainable, prior):
        calls.append(prior)
        if len(calls) == 2:
            raise TrainingBudgetExpired()
        return {"examples": 2, "watched": 0, "clear_at": 1, "chosen": "plain",
                "goal_before": 1.0, "goal_after": 0.5, "loss_before": 1.0, "loss_after": 0.5,
                "right_before": 0.0, "right_after": 0.5, "re_planned": 0, "level_best": 1.0,
                "map": {"examples": []}, "final": [0.5] * len(trainable)}

    monkeypatch.setattr(Tensegrity, "_run", round_or_timeout)
    monkeypatch.setattr(PairTrainable, "all_right", lambda self: False)

    result = eye.train_set("left", pieces, seconds=1.0)

    assert len(calls) == 2
    assert result["rounds"] == 1
    assert eye.knowledge["left"]["chosen"] == "plain"


def test_the_map_is_corrected_by_what_was_tried():
    pair, trainable = _small_set()
    watched_x = torch.randn(3, 16, generator=torch.Generator().manual_seed(5))
    watched = PairTrainable(pair, trainable.inputs, trainable.spreads, watched_x,
                            targets.normal(torch.tensor([0, 1, 0]), 2))
    base = watched.checkpoint()
    start = watched.losses()
    the_map = InfluenceMap(start, watched.watched_losses(), watched.kinds(), watched.watched_kinds(),
                           undecided(2))
    for count in (1, 2):
        table, seen = measure(watched, base, [[0], [1]], count)
        the_map.record_unit([0], count, table[0], seen[0])
        the_map.record_unit([1], count, table[1], seen[1])
    assert seen.shape == (2, 3)
    watched.restore(base)
    watched.train([0, 1], [2.0, 2.0])
    actual = watched.losses() - start
    trial = the_map.record_trial("both", [[0], [1]], [2.0, 2.0], actual, watched.watched_losses() - the_map.watched_start)
    assert torch.allclose(trial["residual"], actual - the_map.additive([[0], [1]], [2.0, 2.0]))
    assert torch.allclose(the_map.predicted([[0], [1]], [2.0, 2.0]), actual, atol=1e-6)
    assert the_map.tried([[0], [1]], [2.0, 2.0])
    far = the_map.correction(torch.full((8,), 200.0))
    assert float(far.norm()) < 1e-6 * max(float(trial["residual"].norm()), 1.0)
    assert the_map.analysis()["examples"][0]["on_watched"] is not None


def test_a_weight_stands_for_trains():
    pair, trainable = _small_set()
    base, start = trainable.checkpoint(), trainable.losses()
    trainable.train([0], [1.0])
    once = float((start - trainable.losses())[0])
    trainable.restore(base)
    trainable.train([0], [5.0])
    five = float((start - trainable.losses())[0])
    assert five > once > 0
    trainable.restore(base)
    assert torch.allclose(trainable.losses(), start)


def test_made_data_keeps_the_shape_and_type_and_text_is_never_varied():
    picture = np.random.default_rng(0).integers(0, 256, (3, 10, 12), dtype=np.uint8)
    made = synthetic_set(picture, "picture", 2, 2)
    assert [h for _, _, h in made] == ["variation"] * 2 + ["void"] * 2 + ["near miss"] * 2
    assert all(a.shape == picture.shape and a.dtype == picture.dtype for a, _, _ in made)
    text = np.frombuffer(b"hello", dtype=np.uint8).reshape(1, -1)
    assert "variation" not in [h for _, _, h in synthetic_set(text, "text", 1, 2)]
    assert np.array_equal(synthetic_set(picture, "picture", 2, 2)[0][0], made[0][0])


def test_one_raw_example_and_made_data_teach_a_concept():
    eye = Eye(slots=4, device="cpu")
    square = np.zeros((3, 16, 16), np.uint8)
    square[:, 4:12, 4:12] = 255
    taken = eye.heads.take("picture", square, Metadata("picture", origin=Origin(source="square.png")))
    knowledge = eye.learn_raw("square", taken, "Andrew")
    assert eye.concepts.pairs["square"].kind == "synthetic"
    assert knowledge["goal_after"] < knowledge["goal_before"]
    raw = eye.readings(taken)[0]["square"]
    assert raw > 0.0
    rng = np.random.default_rng(1)
    voids = [eye.readings(eye.heads.take("picture", rng.integers(0, 256, (3, 16, 16), dtype=np.uint8),
                                         Metadata("picture")))[0]["square"] for _ in range(3)]
    assert all(v < 0.0 for v in voids)
    assert eye.knowledge["square"]["rounds"] >= 1
    assert any(r["role"] == "tensegrity" for r in eye.growth.receipts)


def test_a_concept_whose_networks_have_no_nodes_still_trains_by_tensegrity():
    """Intention (2026-10-04): the live train_eye step failed 11 of 17 runs on 2026-10-02 with
    "element 0 of tensors does not require grad" inside the tensegrity map's trial training
    (influence.measure -> PairTrainable.train -> PopPair.learn_soft -> PopNet._step). The
    concept's network had been pruned to no active node, so its answer was a constant nought
    with nothing behind it and the loss had no gradient. A network with no node must get one
    back before it learns (pairs/revive.py keep_one), and before the round's checkpoint
    (PairTrainable.checkpoint) — or every going back takes the node away again and a round
    that keeps nothing leaves the network dead."""
    eye = Eye(slots=4, device="cpu")
    square = np.zeros((3, 16, 16), np.uint8)
    square[:, 4:12, 4:12] = 255
    taken = eye.heads.take("picture", square, Metadata("picture", origin=Origin(source="square.png")))
    pair = eye.concepts.add_synthetic("square", "Andrew")
    eye.concept_activation.join(pair.name)
    with torch.no_grad():
        pair.pair.normal.model.active_mask.zero_()
        pair.pair.inverse.model.active_mask.zero_()
    knowledge = eye.learn_raw("square", taken, "Andrew", most=2, limit=1)
    assert knowledge["rounds"] == 1
    for side in (pair.pair.normal, pair.pair.inverse):
        assert int((side.model.active_mask > 0.5).sum()) > 0
        assert any(e.get("type") == "started_from_no_nodes" for e in side.events)


def test_the_painter_draws_coarse_to_fine():
    assert [len(level) for level in looks_by_level((32, 32))] == [1, 4, 16, 64]
    painter = Painter(3, "cpu")
    picture = np.zeros((3, 16, 16))
    picture[0] = 1.0
    painter.learn("red", picture)
    made = painter.paint("red", 16, 16, seed=3)
    assert made.shape == (16, 16, 3) and 0.0 <= made.min() and made.max() <= 1.0
    assert np.array_equal(made, painter.paint("red", 16, 16, seed=3))
    assert not np.array_equal(made, painter.paint("red", 16, 16, seed=4))


def test_every_warp_part_is_a_part_of_one_eye(tmp_path):
    book = EyeBook(tmp_path)
    assert book.warp is WarpEye.for_state(tmp_path)
    part = book.pair("decide: go", ["yes", "no"], VECTOR)
    worth = book.pair("worth: code", ["low", "high"], VECTOR)
    eye = book.warp.eye
    assert {"decide: go: yes", "decide: go: no", "worth: code: low"} <= set(eye.concepts.pairs)
    g = torch.Generator().manual_seed(0)
    for _ in range(4):
        x = torch.randn(2, 256, generator=g)
        part.learn(x, ["yes", "no"])
        worth.learn_soft(x, torch.tensor([[0.9, 0.1], [0.2, 0.8]]))
    said = part.read(torch.randn(1, 256, generator=g))[0]
    assert set(said) == {"yes", "no"} and abs(sum(said.values()) - 1.0) < 1e-6
    assert len(book.warp.pending["decide: go"]) == 7, "every fifth example is held back for measuring"
    assert sum(len(p) for n, p in eye.held.items() if n.startswith("decide: go")) == 2
    book.learn("blocks: game", torch.randn(2, 256, generator=g), ["right", "wrong"], ["right", "wrong"], VECTOR)
    assert {"blocks: game", "everything: vector"} <= set(book.tasks())
    done = book.warp.train_pending(made=1, limit=1)
    assert {d["part"] for d in done} >= {"decide: go", "worth: code"}
    # Intention: the map decides which examples stay in a set (#113): what is
    # left is what still teaches (on random records, it can be all of them).
    assert len(book.warp.pending.get("decide: go", [])) <= 7
    assert "everything: vector" not in book.warp.pending
    left = len(book.warp.pending.get("decide: go", []))
    again_done = book.warp.train_pending(made=1, limit=1)
    assert "decide: go" not in {d["part"] for d in again_done}, "nothing new came in, so it is not trained again"
    assert len(book.warp.pending.get("decide: go", [])) == left
    book.save()
    WarpEye.forget(tmp_path)
    again = EyeBook(tmp_path)
    assert again.warp is not book.warp
    assert set(again.tasks()) == set(book.tasks())
    assert "decide: go: yes" in again.warp.eye.concepts.pairs


def test_pictures_go_through_the_eye(tmp_path):
    from PIL import Image
    pictures = EyePictures(tmp_path, longest=8)
    red = np.zeros((8, 8, 3), np.uint8)
    red[..., 0] = 255
    Image.fromarray(red).save(tmp_path / "red.png")
    said = pictures.train_example({"image_path": str(tmp_path / "red.png"), "tag": {"name": "Red"}, "score": 1})
    assert said["subject"] == "red" and "red" in pictures.eye.concepts.pairs
    made = pictures.generate({"name": "red"}, tmp_path / "out.png", seed=1)
    assert (tmp_path / "out.png").is_file() and made["wide"] == 8 and set(made["reading"]) == {"red", "not red"}
    assert np.isfinite(pictures.loss_example({"image_path": str(tmp_path / "red.png"), "tag": "red", "score": 1}))
    pictures.save(tmp_path / "models" / "picture_eye.json")
    back = EyePictures.load(tmp_path / "models" / "picture_eye.json")
    assert back.seen == pictures.seen and back.model_id == "picture-eye-v1"


def test_picture_training_sweeps_sizes_then_returns_to_the_worst_rung():
    from behemoth_eye.eye.warp_pictures import DRAWN, EyePictures, SIZE_SWEEP

    pictures = object.__new__(EyePictures)
    pictures.longest = DRAWN
    pictures.size_trials = {}
    pictures.size_errors = {}
    assert pictures._next_training_size() == SIZE_SWEEP[0]
    pictures.size_trials = {str(size): 1 for size in SIZE_SWEEP}
    pictures.size_errors = {str(size): float(size) for size in SIZE_SWEEP}
    assert pictures._next_training_size() == SIZE_SWEEP[-1]
    assert pictures._next_training_size(256) == 256


def test_concept_pair_and_master_train_and_painter_conditions_distinctly(tmp_path):
    from PIL import Image
    pictures = EyePictures(tmp_path, longest=8)

    # 1. Two different reference images for 'cat' with different distinctive parts
    cat1_img = np.zeros((8, 8, 3), np.uint8)
    cat1_img[..., 0] = 220
    p1 = tmp_path / "cat1.png"
    Image.fromarray(cat1_img).save(p1)

    cat2_img = np.zeros((8, 8, 3), np.uint8)
    cat2_img[..., 2] = 220
    p2 = tmp_path / "cat2.png"
    Image.fromarray(cat2_img).save(p2)

    # Train first example with pointy ears
    res1 = pictures.train_example({
        "image_path": str(p1),
        "tag": {"name": "cat"},
        "tags": ["cat", "pointy_ears"],
        "concept_scores": {"pointy_ears": 0.85},
        "score": 1,
    })
    # Train second example with round ears
    res2 = pictures.train_example({
        "image_path": str(p2),
        "tag": {"name": "cat"},
        "tags": ["cat", "round_ears"],
        "concept_scores": {"round_ears": 0.85},
        "score": 1,
    })

    # Concept pairs learn individually
    assert "cat" in pictures.eye.concepts.pairs
    assert "pointy_ears" in pictures.eye.concepts.pairs
    assert "round_ears" in pictures.eye.concepts.pairs

    # Master and picture parts are queued together for the tensegrity turn (primary + secondary concepts).
    # Intention (2026-10-09, fix 4.2): each picture's ears tag also names the
    # cat's known part "cat ears", which is taught too — 3 concepts a picture.
    assert len(pictures.warp.pending["pictures"]) == 6
    assert len(pictures.warp.pending["everything: picture"]) == 6
    assert "cat ears" in pictures.eye.concepts.pairs

    # Generation with distinct prompt parts produces distinct run vectors and images
    out1_path = tmp_path / "out1.png"
    out2_path = tmp_path / "out2.png"
    gen1 = pictures.generate({"name": "cat", "parts": ["pointy_ears"]}, out1_path, seed=42)
    gen2 = pictures.generate({"name": "cat", "parts": ["round_ears"]}, out2_path, seed=42)

    assert out1_path.is_file() and out2_path.is_file()
    assert gen1["pixels"] != gen2["pixels"], "Painter conditioned on different prompts must not collapse to identical pixels"

    # Backward compatibility: unconditioned paint works
    legacy_paint = pictures.paint("cat", 8, 8, seed=42, conditioning=None)
    assert legacy_paint.shape == (8, 8, 3)



def test_other_concepts_handed_back_and_taught_one_at_a_time(tmp_path):
    """Intention (2026-10-02): with side=False the picture's other concepts are handed back heaviest first, and teach_side teaches each exactly as train_example would have."""
    from PIL import Image
    pictures = EyePictures(tmp_path, longest=8)
    img = np.zeros((8, 8, 3), np.uint8)
    img[..., 1] = 200
    path = tmp_path / "cat.png"
    Image.fromarray(img).save(path)
    said = pictures.train_example({"image_path": str(path), "tag": {"name": "cat"}, "score": 1,
                                   "concept_scores": {"fur": 0.5, "tail": 0.9, "noise": 0.1}}, side=False)
    assert [c for c, _ in said["side"]] == ["tail", "fur"]
    assert said["trained_secondary"] == [] and len(pictures.warp.pending["pictures"]) == 1
    for concept, weight in said["side"]:
        assert pictures.teach_side(str(path), concept, weight)["trained"] == 1
    assert "tail" in pictures.eye.concepts.pairs and "fur" in pictures.eye.concepts.pairs
    assert len(pictures.warp.pending["pictures"]) == 3


def test_warp_eye_route_traces_and_enforces_the_governed_action_boundary():
    warp = object.__new__(WarpEye)
    warp.proven = lambda name: name == "decide: go: yes"
    warp.act = lambda row, names: {names[0]: 0.8} if names else {}
    actions = ["decide: go: yes", "decide: go: no"]
    refused = warp.route("decision:go", {"x": 1}, actions, allowed=[])
    assert refused == {"task": "decision:go", "candidates": actions,
                       "proven": ["decide: go: yes"], "scores": {"decide: go: yes": 0.8},
                       "selected": "decide: go: yes", "authorized": "", "governed": True}
    allowed = warp.route("decision:go", {"x": 1}, actions, allowed=actions)
    assert allowed["authorized"] == "decide: go: yes" and not allowed["governed"]


def test_warp_eye_run_internal_model_returns_full_receipt_and_compares_adapter(tmp_path):
    """Intention (warp_internal_model_bridge): accept multimodal input + context, run concept attachment and
    refeed to settlement, hand to Eye.master once, evaluate governed actions, and compare with the EyePart adapter.
    """
    warp = WarpEye(tmp_path / "eye", device="cpu")
    part = warp.part("decide: go", ["yes", "no"], VECTOR)
    part.learn([{"ready": 1.0}], ["yes"])
    part.learn([{"ready": 0.0}], ["no"])
    eye_action = "decide: go: yes"
    warp.eye.need_action(eye_action, [eye_action, "(rest)"])
    seen = warp.eye.see(warp.piece({"ready": 1.0}, "web"), quiet=True)
    for _ in range(25):
        warp.eye.teach_action(eye_action, seen, eye_action)
    warp.answers[eye_action] = {"times": 10, "same": 9, "did": 5}
    report = warp.run_internal_model(
        {"ready": 1.0},
        context={"round": 3},
        task="decide: go",
        actions=["decide: go: yes", "decide: go: no"],
        allowed=["decide: go: yes", "decide: go: no"],
    )
    assert report["task"] == "decide: go"
    assert report["master_handoff"]["called_once"] is True
    assert report["stop_reason"] in ("activation settled", "population settled")
    assert report["action_stop_reason"] in ("activation settled", "actions settled")
    assert report["proven"] == ["decide: go: yes"]
    assert report["adapter_choice"] in ("yes", "no")
    assert set(report["adapter_shares"]) == {"yes", "no"}
    WarpEye.forget(tmp_path / "eye")


def test_one_reading_teaches_every_concept_the_same(tmp_path):
    """Intention (Andrew, 2026-10-02: "one would be enough"): a picture read once (Eye.lesson) and shared teaches each concept exactly as reading it again for each would."""
    from PIL import Image
    img = np.zeros((8, 8, 3), np.uint8)
    img[..., 2] = 180
    Image.fromarray(img).save(tmp_path / "blue.png")
    weights = []
    for shared in (False, True):
        pictures = EyePictures(tmp_path / str(shared), longest=8)
        taken, _ = pictures._picture(str(tmp_path / "blue.png"))
        ready = pictures.eye.lesson(taken) if shared else None
        for name in ("sky", "water", "blue"):
            pictures.eye.concepts.define(name, name, "test")
        for name in ("sky", "water", "blue"):
            pictures.eye.teach(name, taken, True, rate=0.7, ready=ready)
        weights.append({name: [p.detach().clone() for p in pictures.eye.concepts.pairs[name].pair.normal.model.parameters()]
                        for name in ("sky", "water", "blue")})
    for name in ("sky", "water", "blue"):
        for a, b in zip(weights[0][name], weights[1][name]):
            assert torch.equal(a, b), name


def test_the_painter_says_how_many_passes_it_took(tmp_path):
    painter = Painter(3, "cpu")
    picture = np.zeros((3, 8, 8))
    picture[0] = 1.0
    said = painter.learn("red", picture, gap=1.0)
    assert 1 <= said["passes"] <= 10


def test_the_painter_is_taught_with_what_it_draws_by(tmp_path, monkeypatch):
    """Intention (2026-10-02): the painter learns with the master's answer for the WORDS (_draw_condition) — the answer generate draws with — not the picture's."""
    # Intention (2026-10-04): taught with the words' answer and the picture's own code (eye/picture_codes.py).
    from behemoth_eye.eye.picture_codes import with_code
    from PIL import Image
    pictures = EyePictures(tmp_path, longest=8)
    img = np.zeros((8, 8, 3), np.uint8)
    img[..., 0] = 200
    Image.fromarray(img).save(tmp_path / "cat.png")
    asked, given = [], []
    real_condition, real_learn = pictures._draw_condition, pictures.warp.painter.learn

    def condition(tag, subject):
        asked.append((subject, real_condition(tag, subject)))
        return asked[-1][1]
    monkeypatch.setattr(pictures, "_draw_condition", condition)
    monkeypatch.setattr(pictures.warp.painter, "learn",
                        lambda *a, **k: given.append(np.asarray(k["conditioning"])) or real_learn(*a, **k))
    pictures.train_example({"image_path": str(tmp_path / "cat.png"), "tag": {"name": "cat"}, "score": 1})
    assert len(given) == 1 and asked and asked[0][0] == "cat" and np.allclose(given[0], with_code(asked[0][1], str(tmp_path / "cat.png")))
    pictures.generate({"name": "cat"}, tmp_path / "out.png", seed=3)
    assert asked[-1][0] == "cat" and len(asked) == 2


def test_draw_error_is_steady_and_a_held_painter_comes_back(tmp_path):
    """Intention (2026-10-02, "steady improvements"): the same painter always measures the same; a held painter put back draws exactly as before."""
    from PIL import Image
    pictures = EyePictures(tmp_path, longest=8)
    img = np.zeros((8, 8, 3), np.uint8)
    img[..., 1] = 220
    path = str(tmp_path / "leaf.png")
    Image.fromarray(img).save(path)
    pictures.train_example({"image_path": path, "tag": {"name": "leaf"}, "score": 1})
    first = pictures.draw_error({"name": "leaf"}, [path])
    assert first is not None and 0.0 <= first <= 1.0
    assert pictures.draw_error({"name": "leaf"}, [path]) == first
    assert pictures.draw_error({"name": "leaf"}, [str(tmp_path / "missing.png")]) is None
    fixed = np.linspace(-1.0, 1.0, 256)
    before = pictures.paint({"name": "leaf"}, 8, 8, seed=4, conditioning=fixed)
    held = pictures.hold_painter()
    for _ in range(3):
        pictures.train_example({"image_path": path, "tag": {"name": "leaf"}, "score": 1})
    assert not np.array_equal(pictures.paint({"name": "leaf"}, 8, 8, seed=4, conditioning=fixed), before)
    pictures.put_back_painter(held)
    assert np.array_equal(pictures.paint({"name": "leaf"}, 8, 8, seed=4, conditioning=fixed), before)


def test_the_painter_is_taught_from_the_canvas_a_drawing_has():
    """Intention (2026-10-02, measured): each look is taught from the canvas a drawing would have there — the first look from the grey start, not from the picture."""
    painter = Painter(3, "cpu")
    picture = np.zeros((3, 16, 16))
    picture[0] = 1.0
    from behemoth_eye.eye.ladder.levels import Levels
    lessons = painter._lessons("red", Levels(picture * 2.0 - 1.0), (16, 16), None, seed=5)
    first_rows, first_wanted = lessons[0]
    shown = first_rows[0, -painter.channels * painter.points:]
    assert float(shown.abs().max()) < 0.6
    assert float(first_wanted[0, :painter.points].mean()) > 0.8
    for _ in range(4):
        painter.learn("red", picture, passes=4, seed=1)
    made = painter.paint("red", 16, 16, seed=9)
    assert made[..., 0].mean() > made[..., 1].mean() + 0.2


def test_a_lesson_teaches_at_most_an_even_spread_of_a_large_levels_looks():
    """Intention (Andrew, 2026-10-03: "any size requested"): with `most`, each level teaches no more than that many looks, a different spread each seed; the canvas still has every look laid."""
    from behemoth_eye.eye.ladder.levels import Levels
    painter = Painter(3, "cpu")
    picture = np.random.default_rng(0).random((3, 64, 64)) * 2.0 - 1.0
    full = painter._lessons("x", Levels(picture), (64, 64), None, seed=1)
    some = painter._lessons("x", Levels(picture), (64, 64), None, seed=1, most=16)
    assert [r.shape[0] for r, _ in full] == [1, 4, 16, 64, 256]
    assert [r.shape[0] for r, _ in some] == [1, 4, 16, 16, 16]
    other = painter._lessons("x", Levels(picture), (64, 64), None, seed=2, most=16)
    assert not torch.equal(some[-1][1], other[-1][1])


def test_a_picture_asked_for_at_a_size_is_drawn_and_measured_at_it(tmp_path):
    """Intention (Andrew, 2026-10-03): "it should be able to make images of any size requested"."""
    from PIL import Image
    pictures = EyePictures(tmp_path, longest=8)
    assert pictures.most_looks() == len(looks_by_level((8, 8))[-1])
    img = np.zeros((20, 30, 3), np.uint8)
    img[..., 2] = 200
    path = str(tmp_path / "blue.png")
    Image.fromarray(img).save(path)
    pictures.train_example({"image_path": path, "tag": {"name": "blue"}, "score": 1}, longest=24)
    made = pictures.generate({"name": "blue"}, tmp_path / "wide.png", seed=2, wide=24, high=10)
    with Image.open(tmp_path / "wide.png") as out:
        assert out.size == (24, 10)
    assert made["wide"] == 24 and made["high"] == 10
    pictures.generate({"name": "blue"}, tmp_path / "own.png", seed=2)
    with Image.open(tmp_path / "own.png") as out:
        assert out.size == (8, 8), "an unspecified output keeps the painter's native resolution"
    error = pictures.draw_error({"name": "blue"}, [path], size=[24, 10])
    again = pictures.draw_error({"name": "blue"}, [path], size=[24, 10])
    # Intention (BUILD_LOG 2848): the same words and seeds give the same score; the score is rounded to 6 places,
    # so one step of the last place (CPU sums in a different order) is still the same score. The 23:05 UTC
    # 2026-12-09 start gate failed on 0.180574 vs 0.180573 and set aside three builders' work for it.
    assert error is not None and again is not None and abs(error - again) <= 1.5e-6
    said = pictures.practice("blue", longest=24)
    assert said["drawn again"] == 1


def test_a_rounds_painter_lessons_wait_for_the_master_to_practise(tmp_path, monkeypatch):
    """Intention (2026-10-03, measured): with paint=False the painter is not taught in train_example; practice(fresh=...) teaches it after the master practised, with the answer it then gives."""
    from PIL import Image
    pictures = EyePictures(tmp_path, longest=8)
    img = np.zeros((8, 8, 3), np.uint8)
    img[..., 0] = 210
    path = str(tmp_path / "cat.png")
    Image.fromarray(img).save(path)
    order = []
    real_learn, real_practice = pictures.warp.painter.learn_many, pictures.warp.master_practice.practice
    # Intention (build log 252): practice teaches the painter its pictures together (learn_many).
    monkeypatch.setattr(pictures.warp.painter, "learn_many",
                        lambda items, *a, **k: order.append(("paint", len(items))) or real_learn(items, *a, **k))
    monkeypatch.setattr(pictures.warp.master_practice, "practice",
                        lambda *a, **k: order.append(("master", 0)) or real_practice(*a, **k))
    said = pictures.train_example({"image_path": path, "tag": {"name": "cat"}, "score": 1, "gap": 0.5},
                                  side=False, paint=False)
    assert said["paint later"] == [path, 1.0, 0.5] and order == []
    done = pictures.practice("cat", fresh=[said["paint later"]])
    assert order[0] == ("master", 0) and order[1] == ("paint", 1)
    assert done["painted fresh"] == 1 and done["drawn again"] == 0
    assert pictures.train_example({"image_path": path, "tag": {"name": "cat"}, "score": 1})["paint later"] is None


def test_both_painters_learn_the_same_lessons_and_the_best_drawing_is_kept_apart(tmp_path):
    """Intention (Andrew, 2026-10-05: "it should just be the pair and the master")."""
    from PIL import Image
    pictures = EyePictures(tmp_path, longest=8)
    img = np.zeros((8, 8, 3), np.uint8)
    img[..., 0] = 230
    path = str(tmp_path / "red.png")
    Image.fromarray(img).save(path)
    assert set(pictures.warp.painters) == {"pop"} and pictures.warp.drawing == "pop"
    for _ in range(3):
        pictures.train_example({"image_path": path, "tag": {"name": "red"}, "score": 1})
    assert pictures.warp.painters["pop"].pair.seen > 0
    errors = pictures.draw_errors({"name": "red"}, [path])
    assert set(errors) == {"pop"} and all(0.0 <= e <= 1.0 for e in errors.values())
    best = "pop"
    assert pictures.choose_painter(errors) == best
    # Intention (build log 242): what draws is a copy of the closer painter,
    # kept apart — it draws as that painter did, and later lessons do not change it.
    kept = pictures.warp.painter
    assert kept is pictures.warp.best and kept is not pictures.warp.painters[best]
    assert pictures.draw_error({"name": "red"}, [path], painter="best") == errors[best]
    answer = np.linspace(-1.0, 1.0, 256)

    def drawn(painter):
        """Intention: what a painter draws for one fixed answer — the same answer before and after a lesson."""
        return painter.paint("red", 8, 8, seed=1, conditioning=answer)
    before, learner_before = drawn(kept), drawn(pictures.warp.painters[best])
    pictures.train_example({"image_path": path, "tag": {"name": "red"}, "score": 1})
    assert np.array_equal(drawn(kept), before) and not np.array_equal(drawn(pictures.warp.painters[best]), learner_before)
    again_errors = pictures.draw_errors({"name": "red"}, [path])
    assert set(again_errors) == {"pop", "best"}
    pictures.choose_painter({"pop": 1.0, "best": errors[best]})  # learner worse: the best stays
    assert pictures.warp.best is kept and pictures.warp.best_error == errors[best]
    held = pictures.hold_painter()
    pictures.put_back_painter(held, only="pop")
    pictures.warp.save()
    from behemoth_eye.eye.warp_eye import WarpEye
    WarpEye.forget(tmp_path)
    again = EyePictures(tmp_path, longest=8)
    assert again.warp.drawing == best and set(again.warp.painters) == {"pop"}
    assert again.warp.best is not None and again.warp.best_error == errors[best]
    assert np.allclose(drawn(again.warp.best), drawn(pictures.warp.best), atol=1e-6)
