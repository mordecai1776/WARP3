# WARP2/projects/behemoth_eye/eye/tests/test_concept_scale.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_concept_scale.py
#  Used by   : pytest.
#  Uses      : eye/concept_scale.py (Scale, Balance), eye/concepts.py
#              (ConceptBook.measured, ConceptPair.seen), eye/whole_lessons.py,
#              eye/random_pictures.py, eye/concept_blocks.py,
#              eye/warp_pictures.py (block_lesson),
#              eye/keeping.py (through Eye.save / Eye.load), eye/heads.
#  Description:
#    The running scale is the exact mean and spread of everything taught;
#    the balance makes both sides weigh the same; a picture concept reads
#    through the shared scale and keeps it across a save; a whole lesson
#    teaches the subject, three random pictures and "not" to each other
#    subject that claims the picture; a fitted block lowers its mistake and
#    weighs both sides the same; a round's pictures are taught as blocks,
#    and a piece already answered right teaches nothing more.
#  User intention (Andrew, 2026-10-03): "It should use everything for
#    training"; "We should add randomly generated images to the training as
#    well"; "we need to weight the negative and random in the training block
#    as well" (build log 243).
# ============================================================================
from __future__ import annotations

import numpy as np
import torch

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.concept_scale import Balance, Scale  # noqa: E402
from behemoth_eye.eye.whole_lessons import mistake, whole_lesson  # noqa: E402


def test_the_scale_is_the_exact_running_mean_and_spread():
    """Intention: taught in uneven batches, it ends where one pass over all of it would."""
    torch.manual_seed(0)
    rows = torch.randn(50, 6) * 3 + 2
    scale = Scale()
    for part in (rows[:7], rows[7:8], rows[8:31], rows[31:]):
        scale.learn(part)
    assert torch.allclose(scale.mean, rows.mean(0), atol=1e-5)
    assert torch.allclose(scale(rows).std(0), torch.ones(6), atol=1e-4)
    assert torch.allclose(scale(rows).mean(0), torch.zeros(6), atol=1e-4)
    again = Scale.restore(scale.kept())
    assert torch.equal(again(rows), scale(rows)) and Scale.restore(None) is None


def test_a_scale_that_has_seen_too_little_changes_nothing():
    """Intention: until two rows are seen there is no spread to measure against."""
    scale, row = Scale(), torch.ones(1, 3)
    assert torch.equal(scale(row), row)
    scale.learn(row)
    assert torch.equal(scale(row), row)


def test_the_balance_makes_both_sides_weigh_the_same():
    """Intention: three "is" and twenty-one "is not" lessons each carry half of all lessons."""
    balance = Balance()
    rates = [balance.rate(True, 1.0) for _ in range(3)] + [balance.rate(False, 1.0) for _ in range(21)]
    assert rates[0] == 0.5  # the first lesson: one of one, half for each side
    # Intention: after all 24, a lesson on each side is scaled to half of 24 over its side's count.
    assert balance.rate(True, 1.0) == 25 / (2 * 4) and abs(balance.rate(False, 0.5) - 0.5 * 26 / (2 * 22)) < 1e-12
    assert Balance.restore(balance.kept()).kept() == balance.kept() and Balance.restore(None) is None


def _picture(eye, seed: int, red: bool):
    """Intention: a small picture, mostly red or mostly blue, as the picture head takes it."""
    rng = np.random.default_rng(seed)
    data = rng.normal(30, 20, (3, 24, 24))
    data[0 if red else 2] += 180
    return eye.heads.take("picture", np.clip(data, 0, 255).astype(np.uint8), Metadata("picture"))


def test_a_picture_concept_reads_through_the_shared_scale_and_keeps_it(tmp_path):
    eye = Eye(slots=4, device="cpu")
    eye.define("red", "red pictures", "a test")
    eye.define("plain", "a concept no picture made", "a test")
    pair = eye.concepts.measured("red")
    assert pair.scale is eye.concepts.picture_scale and pair.balance is not None
    assert eye.concepts.pairs["plain"].scale is None and eye.concepts.pairs["plain"].balance is None
    for i in range(3):
        eye.teach("red", _picture(eye, i, True), True)
        eye.teach("red", _picture(eye, 10 + i, False), False)
    assert eye.concepts.picture_scale.count > 0 and pair.balance.kept() == [3.0, 3.0]
    taken = _picture(eye, 99, True)
    before = float(pair.strength(eye.lesson(taken)["inputs"]).mean())
    eye.save(tmp_path / "eye.pt")
    back = Eye.load(tmp_path / "eye.pt", device="cpu")
    again = back.concepts.pairs["red"]
    assert again.scale is back.concepts.picture_scale and again.balance.kept() == [3.0, 3.0]
    assert back.concepts.pairs["plain"].scale is None
    assert abs(float(again.strength(back.lesson(taken)["inputs"]).mean()) - before) < 1e-5


def test_a_whole_lesson_teaches_the_subject_three_random_pictures_and_each_other_that_claims_it():
    eye = Eye(slots=4, device="cpu")
    for name in ("red", "blue", "green"):
        eye.define(name, f"{name} pictures", "a test")
        eye.concepts.measured(name)
    # Intention: "blue" claims the picture (fires on it), "green" already says not.
    eye.concepts.pairs["blue"].strength = lambda inputs, aside=True: torch.full((inputs.shape[0],), 0.6)
    eye.concepts.pairs["green"].strength = lambda inputs, aside=True: torch.full((inputs.shape[0],), -0.6)
    said = whole_lesson(eye, "red", _picture(eye, 1, True), 1.0, ["blue", "green", "red", "never made"])
    assert said["subject"] > 0.0 and len(said["random"]) == 3
    assert set(said["not"]) == {"blue"} and abs(said["not"]["blue"] - 0.8) < 1e-6
    assert eye.concepts.pairs["blue"].balance.kept() == [0.0, 1.0] and eye.concepts.pairs["green"].balance.kept() == [0.0, 0.0]


def test_a_piece_already_answered_right_teaches_nothing():
    """Intention: the mistake is 0 when the strength is already where it should be, so the rate is 0."""
    eye = Eye(slots=4, device="cpu")
    eye.define("red", "red pictures", "a test")
    pair = eye.concepts.pairs["red"]
    ready = eye.lesson(_picture(eye, 1, True))
    pair.strength = lambda inputs, aside=True: torch.ones(inputs.shape[0])
    assert mistake(eye, "red", ready, True) == 0.0 and mistake(eye, "red", ready, False) == 1.0


def test_random_pictures_are_new_each_time_and_keep_the_picture_shape():
    """Intention: a void, a smooth field and a near miss, in the picture's shape and type, marked as generated."""
    from behemoth_eye.eye.random_pictures import random_pieces
    eye = Eye(slots=4, device="cpu")
    taken = _picture(eye, 1, True)
    first, again = random_pieces(eye, taken), random_pieces(eye, taken)
    assert [p.metadata.extra["made"] for p in first] == ["random void", "random smooth", "random near miss"]
    assert all(p.data.shape == taken.data.shape and p.data.dtype == taken.data.dtype for p in first)
    assert all(p.metadata.origin.how == "generated" for p in first)
    assert not np.array_equal(first[0].data, again[0].data)
    assert sorted(first[2].data.reshape(-1)) == sorted(np.asarray(taken.data).reshape(-1))  # its own values, moved


def test_a_fitted_block_lowers_the_mistake_and_stops_when_it_no_longer_falls():
    """Intention (build log 250): a weighted block taught until its mean mistake stops falling."""
    from behemoth_eye.eye.concept_blocks import fitted_block, weighted
    eye = Eye(slots=4, device="cpu")
    eye.define("red", "red pictures", "a test")
    eye.concepts.measured("red")
    block = [(eye.lesson(_picture(eye, i, True)), True) for i in range(4)]
    block += [(eye.lesson(_picture(eye, 10 + i, False)), False) for i in range(8)]
    said = fitted_block(eye, "red", block)
    assert said["steps"] >= 1 and said["after"] <= said["before"] and said["pieces"] == 12
    # Intention: the two sides weigh the same whatever their sizes.
    _, labels, weights = weighted(block, [0.5] * 12)
    on = sum(w for w, l in zip(weights, labels) if l)
    off = sum(w for w, l in zip(weights, labels) if not l)
    assert abs(on - off) < 1e-9
    assert fitted_block(eye, "red", block[:4])["steps"] == 0  # nothing it is not: no block


def test_the_picture_model_teaches_a_round_as_blocks(tmp_path):
    """Intention (build log 250): each label's concept, its pictures against the rest and random ones."""
    from PIL import Image
    from behemoth_eye.eye.warp_pictures import EyePictures
    pictures = EyePictures(tmp_path, longest=8)
    paths = {}
    for name, channel in (("red", 0), ("blue", 2)):
        for i in range(2):
            img = np.zeros((8, 8, 3), np.uint8)
            img[..., channel] = 200 + i * 20
            path = str(tmp_path / f"{name}{i}.png")
            Image.fromarray(img).save(path)
            paths.setdefault(name, []).append(path)
    done = pictures.block_lesson(paths)
    assert {d["concept"] for d in done} == {"red", "blue"}
    # 2 own and their made copies, 2 others and their made copies, 3 random for each own (2026-10-04: augment)
    assert all(d["pieces"] == 2 + 2 + 2 + 2 + 6 for d in done)


def test_the_map_is_held_to_its_time_and_a_late_part_is_taught_as_a_block():
    """Intention (2026-10-03, measured: a 20 s share ran 1014 s, all of it in the map before any trial)."""
    import time
    from behemoth_eye.eye.tensegrity.trainable import TrainingBudgetExpired
    eye = Eye(slots=4, device="cpu")
    eye.define("red", "red pictures", "a test")
    pieces = [(_picture(eye, i, True), True) for i in range(4)] + [(_picture(eye, 10 + i, False), False) for i in range(4)]
    began = time.monotonic()
    try:
        eye.train_set("red", pieces, made=1, limit=1, seconds=0.000001)
        raised = False
    except TrainingBudgetExpired:
        raised = True
    assert raised and time.monotonic() - began < 30.0


def test_the_painter_learns_many_pictures_together_level_by_level():
    """Intention (build log 252): one step per level a pass over every picture still in its passes."""
    from behemoth_eye.eye.painter import Painter, looks_by_level
    painter = Painter(3, "cpu", plain=True)
    red, blue = np.zeros((3, 8, 8)), np.zeros((3, 8, 8))
    red[0], blue[2] = 1.0, 1.0
    levels = len(looks_by_level((8, 8)))
    said = painter.learn_many([{"subject": "red", "picture": red, "passes": 3},
                               {"subject": "blue", "picture": blue, "passes": 1},
                               {"subject": "red", "picture": red[:, :, :4].copy(), "passes": 2}])
    assert said["pictures"] == 3 and said["passes"] == 3 and said["steps"] == 3 * levels
    assert painter.learn_many([]) == {"pictures": 0, "steps": 0}
    assert Painter.passes_for(None) == 4 and Painter.passes_for(1.0) == 10 and Painter.passes_for(0.0, 5) == 5


def test_practice_paints_each_picture_under_its_own_subject(tmp_path):
    """Intention (build log 252): a dog pulled beside the cat is taught to the painter as a dog."""
    from PIL import Image
    from behemoth_eye.eye.warp_pictures import EyePictures
    pictures = EyePictures(tmp_path, longest=8)
    paths = {}
    for name, channel in (("cat", 0), ("dog", 2)):
        img = np.zeros((8, 8, 3), np.uint8)
        img[..., channel] = 220
        path = str(tmp_path / f"{name}.png")
        Image.fromarray(img).save(path)
        paths[name] = path
        pictures.train_example({"image_path": path, "tag": {"name": name}, "score": 1}, paint=False)
    seen = []
    for painter in pictures.warp.painters.values():
        old = painter.learn_many
        painter.learn_many = lambda items, most=0, old=old: (seen.append([i["subject"] for i in items]), old(items, most))[1]
    said = pictures.practice("cat", fresh=[[paths["cat"], 1.0, 0.5], [paths["dog"], 1.0, 0.5]])
    assert said["painted fresh"] == 2 and ["cat", "dog"] in seen
